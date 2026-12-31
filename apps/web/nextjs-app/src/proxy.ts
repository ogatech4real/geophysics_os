import { NextResponse, type NextRequest } from "next/server";
import { createServerClient } from "@supabase/ssr";
import { createProxySessionBridge } from "@/lib/supabase/proxy-session";
import { rateLimiters } from "@/lib/rate-limit/rate-limit";

/**
 * Proxy: Auth checks + IP-based rate limiting
 * Note: Per-email rate limiting must be done in route handlers
 * Note: Do NOT write to DB from proxy
 */
export async function proxy(req: NextRequest) {
  const session = createProxySessionBridge(req);

  const supabase = createServerClient(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!,
    {
      cookies: session.cookies,
    }
  );

  const {
    data: { user },
  } = await supabase.auth.getUser();
  const res = session.response;

  const path = req.nextUrl.pathname;

  // Stable IP extraction (Vercel-compatible)
  const forwardedFor = req.headers.get("x-forwarded-for");
  const ip = forwardedFor ? forwardedFor.split(",")[0].trim() : "unknown";

  // Auth check for protected routes
  if (!user && (path.startsWith("/projects") || path.startsWith("/runs") || path.startsWith("/datasets"))) {
    const url = req.nextUrl.clone();
    url.pathname = "/login";
    url.searchParams.set("intent", "login");
    return session.applyTo(NextResponse.redirect(url));
  }

  // Rate limit auth endpoints (IP-based only, per-email done in route handlers)
  if (path.startsWith("/api/auth/")) {
    const limiter = path.includes("signup") ? rateLimiters.signupIP : rateLimiters.authIP;
    const { success, limit, remaining, reset } = await limiter.limit(`auth:${ip}`);

    if (!success) {
      // Do NOT write to DB from proxy
      // Logging will happen in route handlers
      return session.applyTo(NextResponse.json(
        { error: "Rate limit exceeded" },
        {
          status: 429,
          headers: {
            "X-RateLimit-Limit": limit.toString(),
            "X-RateLimit-Remaining": remaining.toString(),
            "X-RateLimit-Reset": reset.toString(),
          },
        }
      ));
    }

    // Add rate limit headers
    res.headers.set("X-RateLimit-Limit", limit.toString());
    res.headers.set("X-RateLimit-Remaining", remaining.toString());
    res.headers.set("X-RateLimit-Reset", reset.toString());
  }

  // Rate limit expensive endpoints (if authenticated)
  if (user) {
    if (path.startsWith("/api/ai/")) {
      const { success, limit, remaining, reset } = await rateLimiters.aiUser.limit(`ai:${user.id}`);
      if (!success) {
        // Do NOT write to DB from proxy
        return session.applyTo(NextResponse.json(
          { error: "Rate limit exceeded" },
          {
            status: 429,
            headers: {
              "X-RateLimit-Limit": limit.toString(),
              "X-RateLimit-Remaining": remaining.toString(),
              "X-RateLimit-Reset": reset.toString(),
            },
          }
        ));
      }
      res.headers.set("X-RateLimit-Limit", limit.toString());
      res.headers.set("X-RateLimit-Remaining", remaining.toString());
      res.headers.set("X-RateLimit-Reset", reset.toString());
    } else if (path.startsWith("/api/storage/signed-upload")) {
      const { success, limit, remaining, reset } = await rateLimiters.storageUploadUser.limit(
        `storage_upload:${user.id}`
      );
      if (!success) {
        return session.applyTo(NextResponse.json(
          { error: "Rate limit exceeded" },
          {
            status: 429,
            headers: {
              "X-RateLimit-Limit": limit.toString(),
              "X-RateLimit-Remaining": remaining.toString(),
              "X-RateLimit-Reset": reset.toString(),
            },
          }
        ));
      }
      res.headers.set("X-RateLimit-Limit", limit.toString());
      res.headers.set("X-RateLimit-Remaining", remaining.toString());
      res.headers.set("X-RateLimit-Reset", reset.toString());
    } else if (path.startsWith("/api/runs") && req.method === "POST") {
      const { success, limit, remaining, reset } = await rateLimiters.runsPostUser.limit(
        `runs_post:${user.id}`
      );
      if (!success) {
        return session.applyTo(NextResponse.json(
          { error: "Rate limit exceeded" },
          {
            status: 429,
            headers: {
              "X-RateLimit-Limit": limit.toString(),
              "X-RateLimit-Remaining": remaining.toString(),
              "X-RateLimit-Reset": reset.toString(),
            },
          }
        ));
      }
      res.headers.set("X-RateLimit-Limit", limit.toString());
      res.headers.set("X-RateLimit-Remaining", remaining.toString());
      res.headers.set("X-RateLimit-Reset", reset.toString());
    }
  }

  return res;
}

export const config = {
  matcher: [
    "/projects/:path*",
    "/runs/:path*",
    "/datasets/:path*",
    "/artifacts/:path*",
    "/api/auth/:path*",
    "/api/ai/:path*",
    "/api/storage/:path*",
    "/api/runs/:path*",
  ],
};
