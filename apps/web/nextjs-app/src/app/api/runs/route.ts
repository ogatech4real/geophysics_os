import { NextResponse } from "next/server";
import { supabaseServer } from "@/lib/supabase/server";
import { RunCreateSchema } from "@/lib/contracts";
import { Workflows, ERT_QC_WORKFLOW, isSupportedErtInput } from "@/lib/workflows/registry";
import { workflowExecutionEnabled, PROCESSING_UNAVAILABLE } from "@/lib/workflows/execution-gate";
import { hashConfig } from "@/lib/utils/hashing";
import { z } from "zod";

export async function GET() {
  const supabase = await supabaseServer();

  const { data: authData, error: authErr } = await supabase.auth.getUser();
  if (authErr || !authData.user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  const { data, error } = await supabase
    .from("runs")
    .select("*")
    .order("created_at", { ascending: false })
    .limit(100);

  if (error) return NextResponse.json({ error: error.message }, { status: 500 });
  return NextResponse.json(data ?? []);
}

export async function POST(req: Request) {
  const supabase = await supabaseServer();

  const { data: authData, error: authErr } = await supabase.auth.getUser();
  if (authErr || !authData.user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  if (!await workflowExecutionEnabled(supabase)) {
    return NextResponse.json({ error: PROCESSING_UNAVAILABLE }, { status: 503 });
  }

  const parsed = RunCreateSchema.safeParse(await req.json().catch(() => null));
  if (!parsed.success) return NextResponse.json({ error: "Invalid run request" }, { status: 400 });

  const { project_id, workflow_name } = parsed.data;
  const workflow = Workflows.find(w => w.name === workflow_name);
  if (!workflow) {
    return NextResponse.json({ error: "Workflow not enabled for the ERT QC release" }, { status: 400 });
  }

  const config = { ...parsed.data.config };
  const nestedId = config.dataset_id;
  if (nestedId != null && !z.guid().safeParse(nestedId).success) {
    return NextResponse.json({ error: "Invalid dataset ID" }, { status: 400 });
  }
  if (parsed.data.dataset_id != null && nestedId != null &&
      parsed.data.dataset_id !== nestedId) {
    return NextResponse.json({ error: "Conflicting dataset IDs" }, { status: 400 });
  }
  const dataset_id = parsed.data.dataset_id ?? (nestedId as string | null | undefined) ?? null;
  if (dataset_id) config.dataset_id = dataset_id;
  if (workflow_name === ERT_QC_WORKFLOW && (!project_id || !dataset_id)) {
    return NextResponse.json({ error: "ERT QC requires a project and dataset" }, { status: 400 });
  }

  if (dataset_id) {
    const { data: dataset, error: lookupError } = await supabase
      .from("datasets").select("id,project_id,method,format,raw_uri").eq("id", dataset_id).maybeSingle();
    if (lookupError) return NextResponse.json({ error: "Dataset lookup failed" }, { status: 500 });
    if (!dataset) return NextResponse.json({ error: "Dataset not found" }, { status: 404 });
    if (dataset.project_id !== project_id) {
      return NextResponse.json({ error: "Dataset does not belong to project" }, { status: 400 });
    }
    // Registered metadata is authoritative, not caller-supplied configuration.
    if (workflow_name === ERT_QC_WORKFLOW) {
      const { data: input, error: inputError } = await supabase.from("dataset_input_revisions")
        .select("dataset_id,method,format,snapshot_uri,raw_sha256,source_filename").eq("dataset_id", dataset_id).maybeSingle();
      if (inputError) return NextResponse.json({ error: "Input revision lookup failed" }, { status: 500 });
      if (!input) return NextResponse.json({ error: "ERT QC requires a verified input revision; register the source again" }, { status: 400 });
      if (!isSupportedErtInput(input.method, input.format, input.source_filename)) {
        return NextResponse.json({ error: "Input format not enabled for the ERT QC release" }, { status: 400 });
      }
      Object.assign(config, { method: input.method, format: input.format, raw_uri: input.snapshot_uri,
        input_revision_id: input.dataset_id, raw_sha256: input.raw_sha256 });
    } else {
      Object.assign(config, { method: dataset.method, format: dataset.format, raw_uri: dataset.raw_uri });
    }
  }

  const { data, error } = await supabase.rpc("enqueue_workflow_run", {
    p_project_id: project_id,
    p_dataset_id: dataset_id,
    p_workflow_name: workflow_name,
    p_workflow_version: `${workflow.name}@${workflow.version}`,
    p_config: config,
    p_config_hash: hashConfig(config),
  });
  if (error) {
    // The database remains authoritative if gate state changes after our read.
    if (error.code === "55000") return NextResponse.json({ error: PROCESSING_UNAVAILABLE }, { status: 503 });
    const status = error.code === "P0002" ? 404 : error.code === "22023" ? 400 : error.code === "42501" ? 403 : 500;
    return NextResponse.json({ error: status === 500 ? "Run enqueue failed" : error.message }, { status });
  }
  return NextResponse.json(data, { status: 201 });
}
