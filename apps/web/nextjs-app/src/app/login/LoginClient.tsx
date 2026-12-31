"use client";

import { useEffect, useState } from "react";
import { supabaseBrowser } from "@/lib/supabase/browser";
import { NeonCard } from "@/components/NeonCard";

export default function LoginClient() {
  const supabase = supabaseBrowser();

  const [email, setEmail] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [cooldown, setCooldown] = useState(0);

  const disabled = cooldown > 0;

  useEffect(() => {
    if (cooldown <= 0) return;
    const t = setInterval(() => setCooldown((c) => Math.max(0, c - 1)), 1000);
    return () => clearInterval(t);
  }, [cooldown]);

  async function sendMagicLink() {
    setErr(null);
    setMsg(null);

    const trimmed = email.trim();
    if (!trimmed.includes("@")) {
      setErr("Enter a valid email address.");
      return;
    }

    const { error } = await supabase.auth.signInWithOtp({
      email: trimmed,
      options: { emailRedirectTo: `${window.location.origin}/auth/callback` },
    });

    if (error) {
      setErr(error.message);
      return;
    }

    setMsg("Link sent! Check your inbox (and spam folder).");
    setCooldown(12);
  }

  return (
    <NeonCard title="Sign in to Geophysics OS">
      <p className="text-sm text-white/70">
        Enter your email to continue. We&apos;ll send you a secure link—no password needed.
      </p>

      <div className="mt-5">
        <label className="text-xs text-white/60">Email address</label>
        <input
          className="mt-1 w-full rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-sm text-white/90 placeholder:text-white/40 outline-none focus:border-white/20"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="you@domain.com"
          inputMode="email"
          autoComplete="email"
        />

        <div className="mt-2 text-xs text-white/60">
          We’ll email you a secure, time-limited link. No password required.
        </div>

        <button
          onClick={sendMagicLink}
          disabled={disabled}
          className="mt-4 w-full rounded-xl border border-white/10 bg-white/10 px-4 py-2 text-sm hover:bg-white/15 disabled:opacity-50"
        >
          {disabled ? `Link sent (retry in ${cooldown}s)` : "Continue with email"}
        </button>

        {msg ? <div className="mt-3 text-xs text-emerald-300/80">{msg}</div> : null}
        {err ? <div className="mt-3 text-xs text-red-300/80">{err}</div> : null}
      </div>
    </NeonCard>
  );
}
