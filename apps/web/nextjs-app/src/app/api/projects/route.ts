import { NextResponse } from "next/server";
import { supabaseServer } from "@/lib/supabase/server";
import { ProjectCreateSchema } from "@/lib/schemas";

export async function GET() {
  const supabase = supabaseServer();

  const { data: authData, error: authErr } = await supabase.auth.getUser();
  if (authErr || !authData.user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  const { data, error } = await supabase
    .from("projects")
    .select("*")
    .order("created_at", { ascending: false });

  if (error) return NextResponse.json({ error: error.message }, { status: 500 });
  return NextResponse.json(data ?? []);
}

export async function POST(req: Request) {
  const supabase = supabaseServer();

  const { data: authData, error: authErr } = await supabase.auth.getUser();
  if (authErr || !authData.user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  const body = await req.json().catch(() => ({}));
  const parsed = ProjectCreateSchema.safeParse(body);
  if (!parsed.success) return NextResponse.json({ error: parsed.error.flatten() }, { status: 400 });

  const { data: ws, error: wsErr } = await supabase.rpc("current_workspace_id");
  if (wsErr) return NextResponse.json({ error: wsErr.message }, { status: 500 });

  const { data, error } = await supabase
    .from("projects")
    .insert({
      ...parsed.data,
      workspace_id: ws,
      created_by: authData.user.id, // explicit, even though DB default exists
    })
    .select("*")
    .single();

  if (error) return NextResponse.json({ error: error.message }, { status: 500 });
  return NextResponse.json(data, { status: 201 });
}
