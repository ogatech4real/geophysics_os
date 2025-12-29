"use client";

import { useState } from "react";
import { supabaseBrowser } from "@/lib/supabase/browser";
import { NeonCard } from "@/components/NeonCard";
import { TopNav } from "@/components/TopNav";

export default function LoginPage() {
  const supabase = supabaseBrowser();
  const [email, setEmail] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  async function sendMagicLink() {
    setErr(null); setMsg(null);
    const { error } = await supabase.auth.signInWithOtp({
      email,
      options: { emailRedirectTo: `${window.location.origin}/auth/callback` },
    });
    if (error) setErr(error.message);
    else setMsg("Magic link sent. Check your email.");
  }

  return (
    <div className="min-h-screen">
      <TopNav />
      <main className="mx-auto max-w-xl px-6 py-12">
        <NeonCard title="Sign in (Supabase Auth)">
          <p className="text-sm text-white/70">
            Single-tenant mode. Auth is the boundary; workspace scoping is enforced in RLS.
          </p>
          <div className="mt-4">
            <label className="text-xs text-white/60">Email</label>
            <input
              className="mt-1 w-full rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-sm outline-none focus:border-white/20"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@domain.com"
            />
            <button
              onClick={sendMagicLink}
              className="mt-4 w-full rounded-xl border border-white/10 bg-white/10 px-4 py-2 text-sm hover:bg-white/15"
            >
              Send magic link
            </button>
            {msg ? <div className="mt-3 text-xs text-emerald-300/80">{msg}</div> : null}
            {err ? <div className="mt-3 text-xs text-red-300/80">{err}</div> : null}
          </div>
        </NeonCard>
      </main>
    </div>
  );
}
