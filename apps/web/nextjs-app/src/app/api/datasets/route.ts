import { createHash, randomUUID } from "node:crypto";
import { supabaseAdmin } from "@/lib/supabase/admin";
import { NextResponse } from "next/server";
import { supabaseServer } from "@/lib/supabase/server";
import { validateStoragePath } from "@/lib/storage/validate-path";
import { ERT_OBSERVATION_PACKAGE_FORMAT } from "@/lib/ert-observation-package";

export async function GET() {
  const supabase = await supabaseServer();

  const { data: authData, error: authErr } = await supabase.auth.getUser();
  if (authErr || !authData.user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const { data, error } = await supabase
    .from("datasets")
    .select("*")
    .order("created_at", { ascending: false })
    .limit(200);

  if (error) return NextResponse.json({ error: error.message }, { status: 500 });
  return NextResponse.json(data ?? []);
}

export async function POST(req: Request) {
  const supabase = await supabaseServer();

  const { data: authData, error: authErr } = await supabase.auth.getUser();
  if (authErr || !authData.user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const body = await req.json().catch(() => null);
  if (!body || typeof body !== "object" || Array.isArray(body)) {
    return NextResponse.json({ error: "Invalid request body" }, { status: 400 });
  }

  const project_id = body.project_id ?? null;
  const method = body.method ?? "unknown";
  const format = body.format ?? "unknown";
  const raw_uri = body.raw_uri ?? "";
  const metadata = body.metadata ?? {};

  if (typeof method !== "string" || typeof format !== "string" || !format.trim() ||
      format.length > 64 || typeof metadata !== "object" || !metadata || Array.isArray(metadata)) {
    return NextResponse.json({ error: "Invalid dataset metadata" }, { status: 400 });
  }

  const rawPrefix = "supabase://datasets-raw/";
  if (typeof raw_uri !== "string" || !raw_uri.startsWith(rawPrefix)) {
    return NextResponse.json({ error: "raw_uri must reference the raw dataset bucket" }, { status: 400 });
  }
  const pathValidation = validateStoragePath(raw_uri.slice(rawPrefix.length), authData.user.id);
  if (!pathValidation.valid) {
    return NextResponse.json({ error: pathValidation.error }, { status: 400 });
  }

  // Explicit native packages use the existing verified-input snapshot path.
  // Registration pins the requested format, but is not scientific admission.
  if (format.startsWith("ert-observation")) {
    if (format !== ERT_OBSERVATION_PACKAGE_FORMAT || method !== "ert" ||
        !raw_uri.toLowerCase().endsWith(".json")) {
      return NextResponse.json({ error: "Native observation admission requires DC ERT, a .json package and the supported package format" }, { status: 400 });
    }
  }

  if (project_id !== null) {
    const uuidPattern = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
    if (typeof project_id !== "string" || !uuidPattern.test(project_id)) {
      return NextResponse.json({ error: "Invalid project ID" }, { status: 400 });
    }
    const { data: project, error: projectError } = await supabase
      .from("projects").select("id").eq("id", project_id).maybeSingle();
    if (projectError) {
      return NextResponse.json({ error: "Project lookup failed" }, { status: 500 });
    }
    if (!project) {
      return NextResponse.json({ error: "Project not found" }, { status: 404 });
    }
  }

  // FIX: Use get_user_workspace_id() instead of current_workspace_id()
  const { data: ws, error: wsErr } = await supabase.rpc("get_user_workspace_id");
  if (wsErr) return NextResponse.json({ error: wsErr.message }, { status: 500 });
  if (!ws) return NextResponse.json({ error: "User workspace not found. Please ensure you have completed signup." }, { status: 404 });

  if (method === "ert" || method === "ert_ip") {
    if (!project_id) {
      return NextResponse.json({ error: "ERT registration requires a project" }, { status: 400 });
    }
    // Download with the caller's authenticated Storage client, never bypass RLS
    // for source bytes. Bound and hash the exact payload, not client metadata.
    const sourcePath = raw_uri.slice(rawPrefix.length);
    const maxBytes = 20 * 1024 * 1024;
    const { data: sourceInfo, error: infoError } = await supabase.storage.from("datasets-raw").info(sourcePath);
    if (infoError || !sourceInfo) {
      return NextResponse.json({ error: "Raw source not accessible" }, { status: 404 });
    }
    const sourceSize = sourceInfo.size ?? sourceInfo.metadata?.size;
    if (typeof sourceSize !== "number" || !Number.isSafeInteger(sourceSize) || sourceSize < 1 || sourceSize > maxBytes) {
      return NextResponse.json({ error: "ERT input must be between 1 byte and 20 MiB" }, { status: 400 });
    }
    const { data: source, error: sourceError } = await supabase.storage.from("datasets-raw").download(sourcePath);
    if (sourceError || !source) {
      return NextResponse.json({ error: "Raw source not accessible" }, { status: 404 });
    }
    if (source.size < 1 || source.size > maxBytes) {
      return NextResponse.json({ error: "ERT input must be between 1 byte and 20 MiB" }, { status: 400 });
    }
    const bytes = Buffer.from(await source.arrayBuffer());
    const sha256 = createHash("sha256").update(bytes).digest("hex");
    const datasetId = randomUUID();
    const snapshotPath = `${authData.user.id}/${datasetId}/${sha256}/raw`;
    const admin = supabaseAdmin();
    const snapshots = admin.storage.from("datasets-input");
    const { error: stageError } = await snapshots.upload(snapshotPath, bytes, {
      contentType: "application/octet-stream", upsert: false,
    });
    if (stageError) {
      return NextResponse.json({ error: "Unable to stage verified input" }, { status: 502 });
    }
    const { data: readback, error: readbackError } = await snapshots.download(snapshotPath);
    if (readbackError || !readback || readback.size !== bytes.length ||
        !Buffer.from(await readback.arrayBuffer()).equals(bytes)) {
      return NextResponse.json({ error: "Input snapshot verification failed" }, { status: 502 });
    }
    // Never delete staged bytes after an ambiguous RPC failure: registration
    // might already be committed. Unregistered snapshots remain unreadable.
    const { data: registered, error: registrationError } = await admin.rpc("register_verified_ert_dataset", {
      p_dataset_id: datasetId, p_user_id: authData.user.id, p_project_id: project_id,
      p_method: method, p_format: format, p_source_uri: raw_uri,
      p_raw_sha256: sha256, p_size_bytes: bytes.length, p_metadata: metadata,
    });
    if (registrationError || !registered) {
      return NextResponse.json({ error: "Verified input registration failed" }, { status: 500 });
    }
    return NextResponse.json(registered, { status: 201 });
  }

  const { data, error } = await supabase
    .from("datasets")
    .insert({
      workspace_id: ws,
      created_by: authData.user.id,
      project_id,
      method,
      format,
      raw_uri,
      metadata,
    })
    .select("*")
    .single();

  if (error) return NextResponse.json({ error: error.message }, { status: 500 });
  return NextResponse.json(data, { status: 201 });
}
