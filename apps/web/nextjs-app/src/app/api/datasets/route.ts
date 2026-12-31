import { NextResponse } from "next/server";
import { supabaseServer } from "@/lib/supabase/server";
import { validateStoragePath } from "@/lib/storage/validate-path";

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

  const rawPrefix = "supabase://datasets-raw/";
  if (typeof raw_uri !== "string" || !raw_uri.startsWith(rawPrefix)) {
    return NextResponse.json({ error: "raw_uri must reference the raw dataset bucket" }, { status: 400 });
  }
  const pathValidation = validateStoragePath(raw_uri.slice(rawPrefix.length), authData.user.id);
  if (!pathValidation.valid) {
    return NextResponse.json({ error: pathValidation.error }, { status: 400 });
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
