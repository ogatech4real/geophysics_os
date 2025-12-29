"use client";

import Link from "next/link";
import { motion } from "framer-motion";

export function TopNav() {
  return (
    <div className="sticky top-0 z-50 border-b border-white/10 bg-[#060812]/55 backdrop-blur">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
        <Link href="/" className="flex items-center gap-3">
          <motion.div
            className="relative h-9 w-9 overflow-hidden rounded-xl border border-white/10 bg-white/5"
            animate={{ y: [0, -4, 0] }}
            transition={{ duration: 6, repeat: Infinity }}
          >
            <div
              className="absolute inset-0 opacity-40"
              style={{ background: "radial-gradient(circle at 30% 30%, rgba(34,211,238,0.6), transparent 55%)" }}
            />
            <div
              className="absolute inset-0 opacity-40"
              style={{ background: "radial-gradient(circle at 70% 40%, rgba(124,58,237,0.6), transparent 55%)" }}
            />
            <div
              className="absolute left-0 top-0 h-full w-1/3 opacity-20 animate-scan"
              style={{ background: "linear-gradient(90deg, transparent, rgba(255,255,255,0.65), transparent)" }}
            />
          </motion.div>

          <div>
            <div className="text-sm font-semibold tracking-wide">Geophysics OS</div>
            <div className="text-xs text-white/60">Field data to defensible reports—end to end.</div>
          </div>
        </Link>

        <div className="flex items-center gap-4 text-sm">
          <Link href="/projects" className="text-white/70 hover:text-white">Projects</Link>
          <Link href="/runs" className="text-white/70 hover:text-white">Runs</Link>
          <Link href="/physics" className="text-white/70 hover:text-white">Physics</Link>

          <Link
            href="/login?intent=signup"
            className="rounded-xl border border-white/10 bg-white/10 px-3 py-1.5 text-white/85 hover:bg-white/15"
          >
            Get started
          </Link>
        </div>
      </div>
    </div>
  );
}
