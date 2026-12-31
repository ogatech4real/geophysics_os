/**
 * Magic link initiation with rate limiting and CAPTCHA
 * Per-email rate limiting done here (not in middleware)
 */

import { NextResponse } from "next/server";
import { supabaseServer } from "@/lib/supabase/server";
import { rateLimiters } from "@/lib/rate-limit/rate-limit";
import { verifyTurnstileToken } from "@/lib/auth/verify-turnstile";
import { logSecurityEvent } from "@/lib/audit/log-event";

/**
 * Normalize email for rate limiting
 */
function normalizeEmail(email: string): string {
  return email.toLowerCase().trim();
}

export async function POST(req: Request) {
  const supabase = await supabaseServer();

  try {
    const body = await req.json();
    const email = normalizeEmail(body.email || "");
    const turnstileToken = body.turnstileToken as string | undefined;

    if (!email) {
      return NextResponse.json({ error: "Email is required" }, { status: 400 });
    }

    // Verify CAPTCHA (if provided)
    if (turnstileToken) {
      const isValid = await verifyTurnstileToken(turnstileToken);
      if (!isValid) {
        await logSecurityEvent(
          supabase,
          "captcha_failed",
          "login",
          { email },
          undefined,
          undefined,
          req
        );
        return NextResponse.json({ error: "CAPTCHA verification failed" }, { status: 400 });
      }
    }

    // Per-email rate limiting (in route handler, not middleware)
    const emailLimiter = rateLimiters.authEmail;
    const { success: emailSuccess, limit, remaining, reset } = await emailLimiter.limit(
      `email:${email}`
    );

    if (!emailSuccess) {
      await logSecurityEvent(
        supabase,
        "rate_limit_hit",
        "login",
        { email, limiter: "auth_email" },
        undefined,
        undefined,
        req,
        "auth_email"
      );
      return NextResponse.json(
        {
          error: "Rate limit exceeded",
          remaining,
          reset,
        },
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

    // IP-based rate limiting is done in middleware, but we can double-check here
    const forwardedFor = req.headers.get("x-forwarded-for");
    const ip = forwardedFor ? forwardedFor.split(",")[0].trim() : "unknown";
    const ipLimiter = rateLimiters.authIP;
    const { success: ipSuccess } = await ipLimiter.limit(`auth:${ip}`);

    if (!ipSuccess) {
      await logSecurityEvent(
        supabase,
        "rate_limit_hit",
        "login",
        { email, ip, limiter: "auth_ip" },
        undefined,
        undefined,
        req,
        "auth_ip"
      );
      return NextResponse.json({ error: "Rate limit exceeded" }, { status: 429 });
    }

    // Send magic link via Supabase
    const { error } = await supabase.auth.signInWithOtp({
      email,
      options: {
        emailRedirectTo: `${process.env.NEXT_PUBLIC_APP_URL || "http://localhost:3000"}/auth/callback`,
      },
    });

    if (error) {
      await logSecurityEvent(
        supabase,
        "magic_link_error",
        "login",
        { email, error: error.message },
        undefined,
        undefined,
        req
      );
      return NextResponse.json({ error: error.message }, { status: 500 });
    }

    // Log successful magic link initiation
    await logSecurityEvent(
      supabase,
      "magic_link_initiated",
      "login",
      { email },
      undefined,
      undefined,
      req
    );

    return NextResponse.json(
      { message: "Magic link sent to email" },
      { status: 200 }
    );
  } catch (error) {
    console.error("Magic link error:", error);
    return NextResponse.json(
      { error: "Internal server error" },
      { status: 500 }
    );
  }
}

