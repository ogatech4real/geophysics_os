"use client";

import { useRouter } from "next/navigation";
import { CreateProjectForm } from "@/components/CreateProjectForm";

export function ProjectsClient() {
  const router = useRouter();

  return (
    <CreateProjectForm
      onCreated={(project) => {
        router.push(`/projects/${project.id}`);
      }}
    />
  );
}
