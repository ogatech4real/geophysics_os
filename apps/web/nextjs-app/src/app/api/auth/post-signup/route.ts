/**
 * Post-signup handler: Create workspace for new user
 * Call this after Supabase auth signup completes
 * Uses admin client to bypass RLS for workspace creation
 */

import { NextResponse } from "next/server";
import { supabaseServer } from "@/lib/supabase/server";
import { supabaseAdmin } from "@/lib/supabase/admin";
import { requireAuth } from "@/lib/auth/require-auth";
import { logSecurityEvent } from "@/lib/audit/log-event";

export async function POST(req: Request) {
  const supabase = await supabaseServer();
  const admin = supabaseAdmin();

  try {
    // User must be authenticated (just signed up)
    const user = await requireAuth(supabase);

    // Check if workspace already exists (idempotent) - use admin to bypass RLS
    const { data: existing } = await admin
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

    // Create workspace for new user using admin client (bypasses RLS)
    const { data: workspace, error: workspaceError } = await admin
      .from("workspace")
      .insert({
        name: `user-workspace-${user.id}`,
      })
      .select("id")
      .single();

    if (workspaceError) {
      throw new Error(`Failed to create workspace: ${workspaceError.message}`);
    }

    if (!workspace) {
      throw new Error("Workspace creation returned no data");
    }

    // Link user to workspace using admin client
    const { error: linkError } = await admin.from("user_workspaces").insert({
      user_id: user.id,
      workspace_id: workspace.id,
    });

    if (linkError) {
      // If link already exists, that's ok (idempotent)
      if (linkError.code !== "23505") {
        // 23505 is unique violation (already exists)
        throw new Error(`Failed to link workspace: ${linkError.message}`);
      }
    }

    // Log security event
    await logSecurityEvent(
      supabase,
      "user_signup",
      "signup",
      { workspaceId: workspace.id },
      user.id,
      workspace.id,
      req
    );

    return NextResponse.json({ workspaceId: workspace.id }, { status: 201 });
  } catch (error) {
    console.error("Post-signup error:", error);
    return NextResponse.json(
      { error: error instanceof Error ? error.message : "Failed to create workspace" },
      { status: 500 }
    );
  }
}

