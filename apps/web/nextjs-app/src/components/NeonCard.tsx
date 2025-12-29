"use client";

import { motion } from "framer-motion";
import React from "react";
import { cn } from "@/lib/cn";

export function NeonCard(props: React.PropsWithChildren<{ title?: string; className?: string }>) {
  return (
    <motion.div
      className={cn(
        "relative rounded-2xl border border-white/10 bg-white/5 p-6 backdrop-blur",
        "shadow-[0_0_0_1px_rgba(255,255,255,0.06)]",
        props.className
      )}
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35 }}
    >
      <div
        className="pointer-events-none absolute -inset-1 rounded-2xl opacity-60 blur-xl animate-glow"
        style={{
          background:
            "radial-gradient(650px 220px at 15% 10%, rgba(34,211,238,0.26), transparent 60%)," +
            "radial-gradient(480px 240px at 85% 25%, rgba(124,58,237,0.26), transparent 55%)"
        }}
      />
      <div className="relative">
        {props.title ? <div className="mb-3 text-sm font-semibold text-white/80">{props.title}</div> : null}
        {props.children}
      </div>
    </motion.div>
  );
}
