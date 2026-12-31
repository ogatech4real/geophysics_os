import { NextResponse } from "next/server";
import { supabaseServer } from "@/lib/supabase/server";
import { supabaseAdmin } from "@/lib/supabase/admin";

/**
 * Supabase magic-link / OTP callback.
 * Exchanges the URL code for a server session cookie, then redirects.
 * Ensures workspace is created for new users using admin client (bypasses RLS).
 */
export async function GET(request: Request) {
  const url = new URL(request.url);
  const code = url.searchParams.get("code");

  // If no code, route user back to login
  if (!code) {
    return NextResponse.redirect(new URL("/login", url.origin));
  }

  const supabase = await supabaseServer();

  const { data: sessionData, error: exchangeError } = await supabase.auth.exchangeCodeForSession(code);
  if (exchangeError) {
    // If exchange fails, restart auth cleanly
    return NextResponse.redirect(new URL("/login", url.origin));
  }

  // Ensure workspace exists for the user (idempotent)
  // Use admin client to bypass RLS for workspace creation
  if (sessionData.user) {
    try {
      const admin = supabaseAdmin();
      
      // Check if workspace already exists
      const { data: existing } = await admin
        .from("user_workspaces")
        .select("workspace_id")
        .eq("user_id", sessionData.user.id)
        .single();

      if (!existing) {
        // Create unique workspace for user using admin client
        const { data: workspace, error: workspaceError } = await admin
          .from("workspace")
          .insert({
            name: `user-workspace-${sessionData.user.id}`,
          })
          .select("id")
          .single();

        if (workspaceError) {
          console.error("Failed to create workspace:", workspaceError);
        } else if (workspace) {
          // Link user to workspace
          const { error: linkError } = await admin.from("user_workspaces").insert({
            user_id: sessionData.user.id,
            workspace_id: workspace.id,
          });

          if (linkError) {
            // If link already exists, that's ok (idempotent)
            if (linkError.code !== "23505") {
              // 23505 is unique violation (already exists)
              console.error("Failed to link workspace:", linkError);
            }
          }
        }
      }
    } catch (error) {
      // Log error but don't block redirect - workspace creation can be retried via API
      console.error("Workspace creation error in callback:", error);
    }
  }

  // Successful session set via cookies by supabaseServer() cookie adapter
  return NextResponse.redirect(new URL("/projects", url.origin));
}
