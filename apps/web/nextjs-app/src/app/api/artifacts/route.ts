import { NextResponse } from "next/server";
import { supabaseServer } from "@/lib/supabase/server";

export async function GET(req: Request) {
  const supabase = await supabaseServer();

  const { data: authData, error: authErr } = await supabase.auth.getUser();
  if (authErr || !authData.user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  const url = new URL(req.url);
  const run_id = url.searchParams.get("run_id");
  const id = url.searchParams.get("id");

  // artifact details
  if (id) {
    const { data, error } = await supabase.from("artifacts").select("*").eq("id", id).single();
    if (error) return NextResponse.json({ error: error.message }, { status: 500 });
    return NextResponse.json(data);
  }

  // list artifacts (optionally scoped to a run)
  let q = supabase.from("artifacts").select("*").order("created_at", { ascending: false }).limit(200);
  if (run_id) q = q.eq("run_id", run_id);

  const { data, error } = await q;
  if (error) return NextResponse.json({ error: error.message }, { status: 500 });
  return NextResponse.json(data ?? []);
}
