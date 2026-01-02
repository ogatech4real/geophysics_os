import { NextResponse, type NextRequest } from "next/server";
import { createServerClient } from "@supabase/ssr";
import { rateLimiters } from "@/lib/rate-limit/rate-limit";

/**
 * Middleware: Auth checks + IP-based rate limiting
 * Note: Per-email rate limiting must be done in route handlers (Edge cannot parse body safely)
 * Note: Do NOT write to DB from middleware (Edge runtime constraints)
 */
export async function middleware(req: NextRequest) {
  const res = NextResponse.next();

  const supabase = createServerClient(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!,
    {
      cookies: {
        getAll() {
          return req.cookies.getAll();
        },
        setAll(cookies) {
          cookies.forEach(({ name, value, options }) => {
            res.cookies.set(name, value, options);
          });
        },
      },
    }
  );

  const {
    data: { user },
  } = await supabase.auth.getUser();

  const path = req.nextUrl.pathname;

  // Stable IP extraction (Vercel-compatible)
  const forwardedFor = req.headers.get("x-forwarded-for");
  const ip = forwardedFor ? forwardedFor.split(",")[0].trim() : (req.ip ?? "unknown");

  // Auth check for protected routes
  if (!user && (path.startsWith("/projects") || path.startsWith("/runs") || path.startsWith("/datasets"))) {
    const url = req.nextUrl.clone();
    url.pathname = "/login";
    url.searchParams.set("intent", "login");
    return NextResponse.redirect(url);
  }

  // Rate limit auth endpoints (IP-based only, per-email done in route handlers)
  if (path.startsWith("/api/auth/")) {
    const limiter = path.includes("signup") ? rateLimiters.signupIP : rateLimiters.authIP;
    const { success, limit, remaining, reset } = await limiter.limit(`auth:${ip}`);

    if (!success) {
      // Do NOT write to DB from middleware (Edge runtime constraints)
      // Logging will happen in route handlers
      return NextResponse.json(
        { error: "Rate limit exceeded" },
        {
          status: 429,
          headers: {
            "X-RateLimit-Limit": limit.toString(),
            "X-RateLimit-Remaining": remaining.toString(),
            "X-RateLimit-Reset": reset.toString(),
          },
        }
      );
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
        // Do NOT write to DB from middleware (Edge runtime constraints)
        return NextResponse.json(
          { error: "Rate limit exceeded" },
          {
            status: 429,
            headers: {
              "X-RateLimit-Limit": limit.toString(),
              "X-RateLimit-Remaining": remaining.toString(),
              "X-RateLimit-Reset": reset.toString(),
            },
          }
        );
      }
      res.headers.set("X-RateLimit-Limit", limit.toString());
      res.headers.set("X-RateLimit-Remaining", remaining.toString());
      res.headers.set("X-RateLimit-Reset", reset.toString());
    } else if (path.startsWith("/api/storage/signed-upload")) {
      const { success, limit, remaining, reset } = await rateLimiters.storageUploadUser.limit(
        `storage_upload:${user.id}`
      );
      if (!success) {
        return NextResponse.json(
          { error: "Rate limit exceeded" },
          {
            status: 429,
            headers: {
              "X-RateLimit-Limit": limit.toString(),
              "X-RateLimit-Remaining": remaining.toString(),
              "X-RateLimit-Reset": reset.toString(),
            },
          }
        );
      }
      res.headers.set("X-RateLimit-Limit", limit.toString());
      res.headers.set("X-RateLimit-Remaining", remaining.toString());
      res.headers.set("X-RateLimit-Reset", reset.toString());
    } else if (path.startsWith("/api/runs") && req.method === "POST") {
      const { success, limit, remaining, reset } = await rateLimiters.runsPostUser.limit(
        `runs_post:${user.id}`
      );
      if (!success) {
        return NextResponse.json(
          { error: "Rate limit exceeded" },
          {
            status: 429,
            headers: {
              "X-RateLimit-Limit": limit.toString(),
              "X-RateLimit-Remaining": remaining.toString(),
              "X-RateLimit-Reset": reset.toString(),
            },
          }
        );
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
    "/api/auth/:path*",
    "/api/ai/:path*",
    "/api/storage/:path*",
    "/api/runs/:path*",
  ],
};
