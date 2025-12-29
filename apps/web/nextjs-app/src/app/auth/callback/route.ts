import { NextResponse } from "next/server";
import { supabaseServer } from "@/lib/supabase/server";

/**
 * Supabase magic-link / OTP callback.
 * Exchanges the URL code for a server session cookie, then redirects.
 */
export async function GET(request: Request) {
  const url = new URL(request.url);
  const code = url.searchParams.get("code");

  // If no code, route user back to login
  if (!code) {
    return NextResponse.redirect(new URL("/login", url.origin));
  }

  const supabase = supabaseServer();

  const { error } = await supabase.auth.exchangeCodeForSession(code);
  if (error) {
    // If exchange fails, restart auth cleanly
    return NextResponse.redirect(new URL("/login", url.origin));
  }

  // Successful session set via cookies by supabaseServer() cookie adapter
  return NextResponse.redirect(new URL("/projects", url.origin));
}
