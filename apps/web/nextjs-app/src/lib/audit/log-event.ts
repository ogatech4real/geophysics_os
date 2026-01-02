/**
 * Audit logging helper
 * CRITICAL: Do NOT write to DB from middleware (Edge runtime constraints)
 * Call from API route handlers only
 */

import { SupabaseClient } from "@supabase/supabase-js";
import { randomUUID } from "crypto";

/**
 * Log security events
 * Call from API route handlers, NOT middleware
 */
export async function logSecurityEvent(
  supabase: SupabaseClient,
  eventType: string,
  action: string,
  details: Record<string, any>,
  userId?: string,
  workspaceId?: string,
  req?: Request,
  rateLimitBucket?: string
): Promise<string> {
  const requestId = randomUUID(); // Correlation ID

  // Extract IP (stable strategy for Vercel)
  const forwardedFor = req?.headers.get("x-forwarded-for");
  const ip = forwardedFor ? forwardedFor.split(",")[0].trim() : null;

  // Use service role client for inserting security events
  // (regular user client may not have permission)
  const { error } = await supabase.from("security_events").insert({
    event_type: eventType,
    action,
    user_id: userId,
    workspace_id: workspaceId,
    ip_address: ip,
    user_agent: req?.headers.get("user-agent") ?? null,
    endpoint: req?.url ?? null,
    rate_limit_bucket: rateLimitBucket,
    request_id: requestId,
    details,
  });

  if (error) {
    console.error("Failed to log security event:", error);
  }

  return requestId; // Return for correlation
}

