import { NextResponse, type NextRequest } from "next/server";

/**
 * Placeholder middleware for future auth gating.
 * For production: integrate @supabase/ssr session checks and route protection.
 */
export function middleware(_req: NextRequest) {
  return NextResponse.next();
}

export const config = {
  matcher: ["/projects/:path*", "/runs/:path*"],
};
