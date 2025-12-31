"use client";

import { motion } from "framer-motion";
import { cn } from "@/lib/cn";

type Status = "queued" | "running" | "succeeded" | "failed";

interface StatusBadgeProps {
  status: Status;
  className?: string;
  showPulse?: boolean;
}

const statusConfig: Record<Status, { label: string; color: string; bg: string; pulse: string }> = {
  queued: {
    label: "Queued",
    color: "text-amber-400/90",
    bg: "bg-amber-500/10 border-amber-500/20",
    pulse: "bg-amber-400/20",
  },
  running: {
    label: "Running",
    color: "text-cyan-400/90",
    bg: "bg-cyan-500/10 border-cyan-500/20",
    pulse: "bg-cyan-400/30",
  },
  succeeded: {
    label: "Succeeded",
    color: "text-emerald-400/90",
    bg: "bg-emerald-500/10 border-emerald-500/20",
    pulse: "bg-emerald-400/20",
  },
  failed: {
    label: "Failed",
    color: "text-red-400/90",
    bg: "bg-red-500/10 border-red-500/20",
    pulse: "bg-red-400/20",
  },
};

export function StatusBadge({ status, className, showPulse = false }: StatusBadgeProps) {
  const config = statusConfig[status];

  return (
    <motion.span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs font-medium",
        config.color,
        config.bg,
        className
      )}
      initial={{ opacity: 0, scale: 0.9 }}
      animate={{ opacity: 1, scale: 1 }}
      transition={{ duration: 0.2 }}
    >
      {showPulse && (status === "running" || status === "queued") && (
        <motion.span
          className={cn("h-1.5 w-1.5 rounded-full", config.pulse)}
          animate={{
            opacity: [0.4, 1, 0.4],
            scale: [1, 1.2, 1],
          }}
          transition={{
            duration: 1.5,
            repeat: Infinity,
            ease: "easeInOut",
          }}
        />
      )}
      <span>{config.label}</span>
    </motion.span>
  );
}

