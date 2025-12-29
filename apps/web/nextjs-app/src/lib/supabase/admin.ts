import { createClient } from "@supabase/supabase-js";

/**
 * Server-only admin client for privileged operations.
 * Requires SUPABASE_SERVICE_ROLE_KEY in Vercel env vars.
 */
export function supabaseAdmin() {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL!;
  const key = process.env.SUPABASE_SERVICE_ROLE_KEY!;
  return createClient(url, key, {
    auth: { persistSession: false },
  });
}
