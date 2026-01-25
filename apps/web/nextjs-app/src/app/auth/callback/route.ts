import { NextResponse } from "next/server";
import { supabaseServer } from "@/lib/supabase/server";
import { createUserWorkspace } from "@/lib/auth/create-workspace";

/**
 * Supabase magic-link / OTP callback.
 * Exchanges the URL code for a server session cookie, then redirects.
 * Ensures workspace is created for new users.
 */
export async function GET(request: Request) {
  const url = new URL(request.url);
  const code = url.searchParams.get("code");

  // If no code, route user back to login
  if (!code) {
    return NextResponse.redirect(new URL("/login", url.origin));
  }

  const supabase = supabaseServer();

  const { data: sessionData, error: exchangeError } = await supabase.auth.exchangeCodeForSession(code);
  if (exchangeError) {
    // If exchange fails, restart auth cleanly
    return NextResponse.redirect(new URL("/login", url.origin));
  }

  // Ensure workspace exists for the user (idempotent)
  if (sessionData.user) {
    try {
      // Check if workspace already exists
      const { data: existing } = await supabase
        .from("user_workspaces")
        .select("workspace_id")
        .eq("user_id", sessionData.user.id)
        .single();

      if (!existing) {
        // Create workspace for new user
        await createUserWorkspace(supabase, sessionData.user.id);
      }
    } catch (error) {
      // Log error but don't block redirect - workspace creation can be retried
      console.error("Workspace creation error in callback:", error);
    }
  }

  // Successful session set via cookies by supabaseServer() cookie adapter
  return NextResponse.redirect(new URL("/projects", url.origin));
}
