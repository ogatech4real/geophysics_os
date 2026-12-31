import { NextResponse } from "next/server";
import { supabaseServer } from "@/lib/supabase/server";

export async function GET(req: Request) {
  const supabase = await supabaseServer();

  // Require auth
  const { data: authData, error: authErr } = await supabase.auth.getUser();
  if (authErr || !authData.user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const url = new URL(req.url);
  const run_id = url.searchParams.get("run_id");

  if (!run_id) {
    return NextResponse.json({ error: "Missing run_id" }, { status: 400 });
  }

  // Fetch run
  const { data: run, error: runErr } = await supabase
    .from("runs")
    .select("*")
    .eq("id", run_id)
    .single();

  if (runErr?.code === "PGRST116") return NextResponse.json({ error: "Run not found" }, { status: 404 });
  if (runErr) return NextResponse.json({ error: "Run lookup failed" }, { status: 500 });
  if (!run) return NextResponse.json({ error: "Run not found" }, { status: 404 });

  // Never derive this run's normalized file from the dataset's latest pointer.
  const [{ data: jobs, error: jobsErr }, { data: artifacts, error: artErr },
    { data: revision, error: revisionErr }] = await Promise.all([
    supabase.from("jobs").select("*").eq("run_id", run_id).order("created_at", { ascending: false }),
    supabase.from("artifacts").select("*").eq("run_id", run_id).order("created_at", { ascending: false }),
    supabase.from("dataset_qc_revisions").select("*").eq("run_id", run_id).maybeSingle(),
  ]);

  if (jobsErr) return NextResponse.json({ error: jobsErr.message }, { status: 500 });
  if (artErr) return NextResponse.json({ error: artErr.message }, { status: 500 });

  if (revisionErr) return NextResponse.json({ error: "Dataset revision lookup failed" }, { status: 500 });

  const { data: inputRevision, error: inputErr } = run.input_revision_id
    ? await supabase.from("dataset_input_revisions").select("*").eq("dataset_id", run.input_revision_id).single()
    : { data: null, error: null };
  if (inputErr) return NextResponse.json({ error: "Input revision lookup failed" }, { status: 500 });

  return NextResponse.json({
    run,
    input_revision: inputRevision ?? null,
    dataset_revision: revision ?? null,
    jobs: jobs ?? [],
    artifacts: artifacts ?? [],
  });
}
