"use client";

import { motion } from "framer-motion";
import { ScientificCard } from "./ScientificCard";
import { cn } from "@/lib/cn";
import Link from "next/link";

interface MethodCardProps {
  method: string;
  fullName: string;
  description: string;
  status: "reference" | "baseline";
  href?: string;
  icon?: string;
}

export function MethodCard({
  method,
  fullName,
  description,
  status,
  href,
  icon = "⚡",
}: MethodCardProps) {
  const content = (
    <ScientificCard
      variant={status === "reference" ? "accent" : "default"}
      icon={<span className="text-2xl">{icon}</span>}
      className="h-full"
    >
      <div className="mb-2 flex items-center justify-between">
        <span className="text-xs font-medium uppercase tracking-wider text-white/50">{method}</span>
        <span
          className={cn(
            "rounded px-1.5 py-0.5 text-xs font-medium",
            status === "reference"
              ? "bg-cyan-500/20 text-cyan-400/90"
              : "bg-white/10 text-white/70"
          )}
        >
          {status === "reference" ? "Reference" : "Baseline"}
        </span>
      </div>
      <h4 className="mb-2 text-base font-semibold text-white/90">{fullName}</h4>
      <p className="text-sm leading-relaxed text-white/70">{description}</p>
    </ScientificCard>
  );

  if (href) {
    return (
      <Link href={href} className="block h-full">
        <motion.div
          whileHover={{ scale: 1.02 }}
          whileTap={{ scale: 0.98 }}
          transition={{ duration: 0.2 }}
        >
          {content}
        </motion.div>
      </Link>
    );
  }

  return content;
}

