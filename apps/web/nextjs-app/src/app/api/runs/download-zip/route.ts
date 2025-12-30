import { NextResponse } from "next/server";
import { supabaseServer } from "@/lib/supabase/server";

export async function GET(req: Request) {
  const supabase = supabaseServer();
  const { data: auth } = await supabase.auth.getUser();
  if (!auth?.user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  const url = new URL(req.url);
  const run_id = url.searchParams.get("run_id");
  if (!run_id) return NextResponse.json({ error: "Missing run_id" }, { status: 400 });

  const { data: artifact } = await supabase
    .from("artifacts")
    .select("*")
    .eq("run_id", run_id)
    .eq("type", "results_zip")
    .single();

  if (!artifact) return NextResponse.json({ error: "No ZIP available" }, { status: 404 });

  const { data } = await supabase.storage
    .from(artifact.bucket)
    .createSignedUrl(artifact.path, 60);

  return NextResponse.json({ url: data?.signedUrl });
}
