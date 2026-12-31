import { NextResponse } from "next/server";
import { supabaseServer } from "@/lib/supabase/server";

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

  const body = await req.json().catch(() => ({}));

  const project_id = body.project_id ?? null;
  const workflow_name = body.workflow_name ?? "unknown";
  const config = body.config ?? {};
  
  // Compute deterministic config hash
  const { hashConfig } = await import("@/lib/utils/hashing");
  const config_hash = hashConfig(config);

  // FIX: Use get_user_workspace_id() instead of current_workspace_id()
  const { data: ws, error: wsErr } = await supabase.rpc("get_user_workspace_id");
  if (wsErr) return NextResponse.json({ error: wsErr.message }, { status: 500 });
  if (!ws) return NextResponse.json({ error: "User workspace not found. Please ensure you have completed signup." }, { status: 404 });

  // Get workflow version from registry
  const { Workflows } = await import("@/lib/workflows/registry");
  const workflow = Workflows.find((w) => w.name === workflow_name);
  const workflow_version = workflow ? `${workflow.name}@${workflow.version}` : `${workflow_name}@0.1.0`;

  const { data: run, error: runErr } = await supabase
    .from("runs")
    .insert({
      workspace_id: ws,
      created_by: authData.user.id,
      project_id,
      workflow_name,
      workflow_version,
      config,
      config_hash,
      status: "queued",
    })
    .select("*")
    .single();

  if (runErr) return NextResponse.json({ error: runErr.message }, { status: 500 });

  const { error: jobErr } = await supabase.from("jobs").insert({
    workspace_id: ws,
    created_by: authData.user.id,
    run_id: run.id,
    kind: "workflow",
    status: "queued",
    payload: { workflow_name, config },
  });

  if (jobErr) return NextResponse.json({ error: jobErr.message, run }, { status: 500 });

  return NextResponse.json({ run }, { status: 201 });
}
