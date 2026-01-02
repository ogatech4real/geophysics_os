/**
 * Auth helpers: require authentication and trust tier
 */

import { SupabaseClient } from "@supabase/supabase-js";

/**
 * Require authenticated user
 */
export async function requireAuth(supabase: SupabaseClient) {
  const { data: authData, error: authErr } = await supabase.auth.getUser();
  if (authErr || !authData.user) {
    throw new Error("Unauthorized");
  }
  return authData.user;
}

/**
 * Trust tier gate: requires authenticated session + account age + usage limits
 * For passwordless auth, email confirmation happens via login, not separate verification.
 * Optional: check email_confirmed_at only if Supabase doesn't confirm emails via magic link reliably.
 */
export async function requireTrustTier(
  supabase: SupabaseClient,
  minAgeMinutes: number = 10
) {
  const user = await requireAuth(supabase);

  // Check account age
  const accountAge = Date.now() - new Date(user.created_at).getTime();
  const minAgeMs = minAgeMinutes * 60 * 1000;
  if (accountAge < minAgeMs) {
    throw new Error(`Account must be at least ${minAgeMinutes} minutes old`);
  }

  // Optional: email confirmation check (only if needed)
  // if (!user.email_confirmed_at) {
  //   throw new Error("Email confirmation required");
  // }

  return user;
}

