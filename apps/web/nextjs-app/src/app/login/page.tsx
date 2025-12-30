import { Suspense } from "react";
import { TopNav } from "@/components/TopNav";
import LoginClient from "./LoginClient";

export default function LoginPage() {
  return (
    <div className="min-h-screen bg-mesh vignette">
      <TopNav />
      <main className="mx-auto max-w-xl px-6 py-12">
        <Suspense fallback={<div className="text-sm text-white/70">Loading…</div>}>
          <LoginClient />
        </Suspense>
      </main>
    </div>
  );
}
