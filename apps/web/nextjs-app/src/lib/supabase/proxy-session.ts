import { NextResponse, type NextRequest } from "next/server.js";
import type { CookieMethodsServer } from "@supabase/ssr";

const CACHE_HEADERS = ["cache-control", "expires", "pragma"] as const;

/** Preserve refreshed auth cookies on both the forwarded request and the response. */
export function createProxySessionBridge(request: NextRequest) {
  let response = NextResponse.next({ request });

  function applyTo(target: NextResponse): NextResponse {
    for (const cookie of response.cookies.getAll()) {
      target.cookies.set(cookie);
    }
    for (const header of CACHE_HEADERS) {
      const value = response.headers.get(header);
      if (value !== null) target.headers.set(header, value);
    }
    return target;
  }

  const cookies: CookieMethodsServer = {
    getAll() {
      return request.cookies.getAll();
    },
    setAll(cookiesToSet, headers) {
      for (const { name, value } of cookiesToSet) {
        request.cookies.set(name, value);
      }
      // Rebuild the forwarded request with the updated Cookie header. Retain
      // earlier writes if the SDK calls setAll more than once.
      const next = applyTo(NextResponse.next({ request }));
      for (const { name, value, options } of cookiesToSet) {
        next.cookies.set(name, value, options);
      }
      for (const [name, value] of Object.entries(headers)) {
        next.headers.set(name, value);
      }
      response = next;
    },
  };

  return {
    cookies,
    get response() { return response; },
    applyTo,
  };
}
