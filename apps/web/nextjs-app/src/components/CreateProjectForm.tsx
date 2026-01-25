"use client";

import { useState } from "react";

type Project = { id: string; name: string; description?: string | null };

export function CreateProjectForm({ onCreated }: { onCreated: (project: Project) => void }) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  async function submit() {
    setErr(null);
    setBusy(true);
    try {
      const res = await fetch("/api/projects", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name, description }),
      });
      const data = await res.json().catch(() => ({}));
      
      if (!res.ok) {
        // Handle workspace not found error specifically
        if (res.status === 404 && data?.error?.includes("workspace")) {
          throw new Error("Workspace not found. Please refresh the page and try again. If the issue persists, please contact support.");
        }
        throw new Error(data?.error ?? "Failed to create project");
      }

      setName("");
      setDescription("");

      // ✅ redirect needs the created id
      onCreated(data as Project);
    } catch (e: any) {
      setErr(e?.message ?? "Error creating project");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="rounded-2xl border border-white/10 bg-white/5 p-4">
      <div className="text-sm font-semibold text-white/80">Create project</div>

      <div className="mt-3 grid gap-3">
        <input
          className="w-full rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-sm outline-none focus:border-white/20"
          placeholder="Project name"
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <textarea
          className="w-full rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-sm outline-none focus:border-white/20"
          placeholder="Description (optional)"
          rows={3}
          value={description}
          onChange={(e) => setDescription(e.target.value)}
        />
        <button
          disabled={busy || name.trim().length < 2}
          onClick={submit}
          className="rounded-xl border border-white/10 bg-white/10 px-4 py-2 text-sm hover:bg-white/15 disabled:opacity-50"
        >
          {busy ? "Creating..." : "Create"}
        </button>

        {err ? <div className="text-xs text-red-300/80">{err}</div> : null}
      </div>
    </div>
  );
}
