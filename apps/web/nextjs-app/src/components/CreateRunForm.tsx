"use client";

import Link from "next/link";

type Project = { id: string; name: string };

export function CreateRunForm({ projects }: { projects: Project[] }) {
  return (
    <div className="rounded-2xl border border-white/10 bg-white/5 p-4">
      <div className="text-sm font-semibold text-white/80">New ERT QC run</div>
      <p className="my-3 text-sm text-white/70">Select a project and register a supported dataset before starting quality control.</p>
      <ul className="grid gap-2">
        {projects.map(project => (
          <li key={project.id}>
            <Link className="text-sm text-cyan-300 underline" href={`/projects/${project.id}`}>{project.name}</Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
