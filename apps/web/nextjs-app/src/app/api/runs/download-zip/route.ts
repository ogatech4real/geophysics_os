import { NextResponse } from "next/server";
import { supabaseServer } from "@/lib/supabase/server";

export async function POST(req: Request) {
  const supabase = await supabaseServer();

  const { data: authData, error: authErr } = await supabase.auth.getUser();
  if (authErr || !authData.user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  const body = await req.json().catch(() => ({}));
  const run_id = String(body.run_id || "");
  if (!run_id) return NextResponse.json({ error: "run_id is required" }, { status: 400 });

  // Convention: worker writes zip here
  const bucket = "artifacts";
  const path = `${authData.user.id}/${run_id}/bundle/results.zip`;

  // Optional: ensure file exists by checking artifacts table or storage list.
  // For now, just sign; if missing, Supabase will error.
  const { data, error } = await supabase.storage.from(bucket).createSignedUrl(path, 120);

  if (error) {
    return NextResponse.json(
      { error: `Zip not available yet. Ensure worker generated ${bucket}/${path}. ${error.message}` },
      { status: 400 }
    );
  }

  return NextResponse.json({ signedUrl: data.signedUrl });
}
