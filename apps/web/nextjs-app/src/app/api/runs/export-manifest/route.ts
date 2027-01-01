import { NextResponse } from "next/server";
import { z } from "zod";
import { supabaseServer } from "@/lib/supabase/server";
import { buildExportDescriptor } from "@/lib/export/build-manifest";

// RLS-scoped descriptor only. Storage is signed separately through the
// existing exact-path authorization endpoint, never by a service-role client.
export async function GET(req: Request) {
  const supabase = await supabaseServer();
  const { data: auth, error: authErr } = await supabase.auth.getUser();
  if (authErr || !auth.user) return NextResponse.json({error:"Unauthorized"},{status:401});
  const id = new URL(req.url).searchParams.get("run_id");
  if (!z.guid().safeParse(id).success) return NextResponse.json({error:"Invalid run ID"},{status:400});
  const {data:run,error:runError} = await supabase.from("runs").select("*").eq("id",id).eq("created_by",auth.user.id).maybeSingle();
  if (runError) return NextResponse.json({error:"Run lookup failed"},{status:500});
  if (!run) return NextResponse.json({error:"Run not found"},{status:404});
  const unavailable = () => NextResponse.json({error:"No complete committed ERT QC publication is available for export."},{status:409});
  if (run.status !== "succeeded" || run.workflow_name !== "ert_qc" || !run.input_revision_id) return unavailable();
  const [input, revision, jobs, artifacts] = await Promise.all([
    supabase.from("dataset_input_revisions").select("*").eq("dataset_id",run.input_revision_id).maybeSingle(),
    supabase.from("dataset_qc_revisions").select("*").eq("run_id",id).maybeSingle(),
    supabase.from("jobs").select("*").eq("run_id",id),
    supabase.from("artifacts").select("*").eq("run_id",id),
  ]);
  if (input.error || revision.error || jobs.error || artifacts.error)
    return NextResponse.json({error:"Publication lookup failed"},{status:500});
  if (!input.data || !revision.data) return unavailable();
  try {
    return NextResponse.json(buildExportDescriptor(auth.user.id,run,input.data,revision.data,jobs.data ?? [],artifacts.data ?? []));
  } catch {
    return unavailable();
  }
}
