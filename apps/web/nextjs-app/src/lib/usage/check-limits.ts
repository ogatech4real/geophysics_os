/**
 * Usage limits: Check and increment usage for cost containment
 */

import { SupabaseClient } from "@supabase/supabase-js";

export type LimitType = "ai_requests" | "ai_tokens" | "run_creations" | "storage_uploads_mb";

export interface UsageLimitResult {
  allowed: boolean;
  remaining: number;
  limit: number;
}

/**
 * Free tier limits (configurable)
 */
export const FREE_TIER_LIMITS = {
  ai_requests: 50, // per day
  ai_tokens: 100_000, // per day
  run_creations: 100, // per day
  storage_uploads_mb: 1024, // 1 GB per day
} as const;

/**
 * Check if usage limit allows the operation
 */
export async function checkUsageLimit(
  supabase: SupabaseClient,
  userId: string,
  limitType: LimitType,
  amount: number
): Promise<UsageLimitResult> {
  const today = new Date().toISOString().split("T")[0];

  // Get or create usage record
  const { data: usage, error } = await supabase
    .from("usage_limits")
    .select("*")
    .eq("user_id", userId)
    .eq("day", today)
    .single();

  if (error && error.code !== "PGRST116") {
    // Not found is ok (will create), but other errors are not
    throw error;
  }

  const current = usage?.[limitType] ?? 0;
  const limit = FREE_TIER_LIMITS[limitType];
  const newTotal = current + amount;

  const allowed = newTotal <= limit;
  const remaining = Math.max(0, limit - current);

  return { allowed, remaining, limit };
}

/**
 * Increment usage after successful operation
 */
export async function incrementUsage(
  supabase: SupabaseClient,
  userId: string,
  limitType: LimitType,
  amount: number
): Promise<void> {
  const today = new Date().toISOString().split("T")[0];

  // Upsert usage record
  const { error } = await supabase
    .from("usage_limits")
    .upsert(
      {
        user_id: userId,
        day: today,
        [limitType]: amount,
      },
      {
        onConflict: "user_id,day",
        ignoreDuplicates: false,
      }
    )
    .select()
    .single();

    if (error) {
      // If record exists, increment
      const { error: updateError } = await supabase.rpc("increment_usage", {
        p_user_id: userId,
        p_day: today,
        p_limit_type: limitType,
        p_amount: amount,
      });

      if (updateError) {
        // Fallback: manual increment
        const { data: current } = await supabase
          .from("usage_limits")
          .select("*")
          .eq("user_id", userId)
          .eq("day", today)
          .single();

        const currentValue = current?.[limitType] as number | undefined;
        const newValue = (currentValue ?? 0) + amount;

        await supabase
          .from("usage_limits")
          .upsert(
            {
              user_id: userId,
              day: today,
              [limitType]: newValue,
            } as Record<string, any>,
            {
              onConflict: "user_id,day",
            }
          );
      }
    }
}

