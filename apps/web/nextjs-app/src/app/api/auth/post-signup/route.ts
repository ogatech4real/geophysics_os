/**
 * Post-signup handler: Create workspace for new user
 * Call this after Supabase auth signup completes
 */

import { NextResponse } from "next/server";
import { supabaseServer } from "@/lib/supabase/server";
import { requireAuth } from "@/lib/auth/require-auth";
import { createUserWorkspace } from "@/lib/auth/create-workspace";
import { logSecurityEvent } from "@/lib/audit/log-event";

export async function POST(req: Request) {
  const supabase = supabaseServer();

  try {
    // User must be authenticated (just signed up)
    const user = await requireAuth(supabase);

    // Check if workspace already exists (idempotent)
    const { data: existing } = await supabase
      .from("user_workspaces")
      .select("workspace_id")
      .eq("user_id", user.id)
      .single();

    if (existing) {
      // Workspace already exists, return it
      return NextResponse.json(
        { workspaceId: existing.workspace_id },
        { status: 200 }
      );
    }

    // Create workspace for new user
    const { workspaceId } = await createUserWorkspace(supabase, user.id);

    // Log security event
    await logSecurityEvent(
      supabase,
      "user_signup",
      "signup",
      { workspaceId },
      user.id,
      workspaceId,
      req
    );

    return NextResponse.json({ workspaceId }, { status: 201 });
  } catch (error) {
    console.error("Post-signup error:", error);
    return NextResponse.json(
      { error: error instanceof Error ? error.message : "Failed to create workspace" },
      { status: 500 }
    );
  }
}

