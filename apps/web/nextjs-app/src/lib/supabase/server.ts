import { cookies } from "next/headers";
import { createServerClient } from "@supabase/ssr";

// Server Components are read-only; the Proxy refreshes their session first.
// Route handlers (including the auth callback) must persist cookie writes.
export async function supabaseServer({ readOnly = false } = {}) {
  const cookieStore = await cookies();
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL!;
  const anon = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!;

  return createServerClient(url, anon, {
    cookies: {
      getAll() {
        return cookieStore.getAll();
      },
      setAll(cookiesToSet) {
        if (readOnly) return;
        for (const { name, value, options } of cookiesToSet) {
          cookieStore.set(name, value, options);
        }
        // Next.js cookies() cannot set cache headers; next.config disables
        // caching for all authentication and application data routes.
      },
    },
  });
}
