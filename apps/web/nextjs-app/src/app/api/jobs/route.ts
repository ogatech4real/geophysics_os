import { NextResponse } from "next/server";
import { supabaseServer } from "@/lib/supabase/server";

export async function GET(req: Request) {
  const supabase = await supabaseServer();

  // Require auth (consistent with your other API routes)
  const { data: authData, error: authErr } = await supabase.auth.getUser();
  if (authErr || !authData.user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const url = new URL(req.url);
  const run_id = url.searchParams.get("run_id");

  let q = supabase
    .from("jobs")
    .select("*")
    .order("created_at", { ascending: false })
    .limit(200);

  if (run_id) q = q.eq("run_id", run_id);

  const { data, error } = await q;

  if (error) return NextResponse.json({ error: error.message }, { status: 500 });
  return NextResponse.json(data ?? []);
}
