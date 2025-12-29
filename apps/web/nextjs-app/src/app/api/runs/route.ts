import { NextResponse } from "next/server";
import { supabaseServer } from "@/lib/supabase/server";

export async function GET() {
  const supabase = supabaseServer();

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
  const supabase = supabaseServer();

  const { data: authData, error: authErr } = await supabase.auth.getUser();
  if (authErr || !authData.user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  const body = await req.json().catch(() => ({}));

  const project_id = body.project_id ?? null;
  const workflow_name = body.workflow_name ?? "unknown";
  const config = body.config ?? {};
  const config_hash = "placeholder-hash";

  const { data: ws, error: wsErr } = await supabase.rpc("current_workspace_id");
  if (wsErr) return NextResponse.json({ error: wsErr.message }, { status: 500 });

  const { data: run, error: runErr } = await supabase
    .from("runs")
    .insert({
      workspace_id: ws,
      created_by: authData.user.id,
      project_id,
      workflow_name,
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
