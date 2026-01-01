"use client";

import Link from "next/link";
import { BrandLogo } from "./BrandLogo";

export function TopNav() {
  return (
    <div className="sticky top-0 z-50 border-b border-white/10 bg-[#060812]/55 backdrop-blur">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
        <BrandLogo size="md" variant="icon-text" href="/" showAnimation={true} />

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
