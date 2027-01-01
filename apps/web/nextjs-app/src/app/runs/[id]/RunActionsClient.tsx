import { NeonCard } from "@/components/NeonCard";

export function RunActionsClient() {
  return (
    <NeonCard title="Results availability">
      <p className="text-sm text-white/70">
        View individual committed artifacts when the run succeeds. Bundle export and AI interpretation
        are not enabled in this release.
      </p>
    </NeonCard>
  );
}
