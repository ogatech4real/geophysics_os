/**
 * Workspace creation helper for new user signup
 * Called after Supabase auth creates the user
 */

import { SupabaseClient } from "@supabase/supabase-js";

/**
 * Create workspace for a new user
 * This should be called after user signup completes
 */
export async function createUserWorkspace(
  supabase: SupabaseClient,
  userId: string
): Promise<{ workspaceId: string }> {
  // Create unique workspace for user
  const { data: workspace, error: workspaceError } = await supabase
    .from("workspace")
    .insert({
      name: `user-workspace-${userId}`,
    })
    .select("id")
    .single();

  if (workspaceError) {
    throw new Error(`Failed to create workspace: ${workspaceError.message}`);
  }

  // Link user to workspace
  const { error: linkError } = await supabase.from("user_workspaces").insert({
    user_id: userId,
    workspace_id: workspace.id,
  });

  if (linkError) {
    // If link already exists, that's ok (idempotent)
    if (linkError.code !== "23505") {
      // 23505 is unique violation (already exists)
      throw new Error(`Failed to link workspace: ${linkError.message}`);
    }
  }

  return { workspaceId: workspace.id };
}

