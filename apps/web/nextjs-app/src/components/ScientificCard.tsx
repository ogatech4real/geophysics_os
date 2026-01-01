"use client";

import { motion } from "framer-motion";
import React from "react";
import { cn } from "@/lib/cn";

interface ScientificCardProps extends React.PropsWithChildren {
  title?: string;
  subtitle?: string;
  className?: string;
  variant?: "default" | "accent" | "subtle";
  icon?: React.ReactNode;
  onClick?: () => void;
}

export function ScientificCard({
  title,
  subtitle,
  children,
  className,
  variant = "default",
  icon,
  onClick,
}: ScientificCardProps) {
  const variants = {
    default: "border-white/10 bg-white/5",
    accent: "border-cyan-500/20 bg-cyan-500/5",
    subtle: "border-white/5 bg-white/2",
  };

  return (
    <motion.div
      className={cn(
        "group relative rounded-2xl border p-6 backdrop-blur-sm transition-all duration-300",
        "hover:border-white/20 hover:bg-white/8",
        onClick && "cursor-pointer",
        variants[variant],
        className
      )}
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, ease: [0.16, 1, 0.3, 1] }}
      onClick={onClick}
    >
      {/* Subtle glow on hover */}
      <div
        className="pointer-events-none absolute -inset-px rounded-2xl opacity-0 blur-xl transition-opacity duration-300 group-hover:opacity-30"
        style={{
          background:
            variant === "accent"
              ? "radial-gradient(600px circle at 50% 50%, rgba(34,211,238,0.15), transparent)"
              : "radial-gradient(600px circle at 50% 50%, rgba(255,255,255,0.08), transparent)",
        }}
      />

      <div className="relative">
        {(title || icon) && (
          <div className="mb-4 flex items-start justify-between gap-3">
            <div className="flex-1">
              {title && (
                <h3 className="text-base font-semibold text-white/90 leading-tight">{title}</h3>
              )}
              {subtitle && (
                <p className="mt-1 text-xs text-white/60 leading-relaxed">{subtitle}</p>
              )}
            </div>
            {icon && (
              <div className="flex-shrink-0 text-white/40 transition-colors group-hover:text-white/60">
                {icon}
              </div>
            )}
          </div>
        )}
        <div className="text-sm text-white/75 leading-relaxed">{children}</div>
      </div>
    </motion.div>
  );
}

