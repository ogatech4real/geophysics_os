import { NextResponse } from "next/server";
import { supabaseServer } from "@/lib/supabase/server";
import { z } from "zod";
import { ProjectCreateSchema } from "@/lib/schemas";

export async function GET() {
  const supabase = await supabaseServer();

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
  const supabase = await supabaseServer();

  const { data: authData, error: authErr } = await supabase.auth.getUser();
  if (authErr || !authData.user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  const body = await req.json().catch(() => ({}));
  const parsed = ProjectCreateSchema.safeParse(body);
  if (!parsed.success) return NextResponse.json({ error: z.flattenError(parsed.error) }, { status: 400 });

  // FIX: Use get_user_workspace_id() instead of current_workspace_id()
  const { data: ws, error: wsErr } = await supabase.rpc("get_user_workspace_id");
  if (wsErr) return NextResponse.json({ error: wsErr.message }, { status: 500 });
  if (!ws) return NextResponse.json({ error: "User workspace not found. Please ensure you have completed signup." }, { status: 404 });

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
