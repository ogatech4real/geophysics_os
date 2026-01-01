"use client";

import Image from "next/image";
import Link from "next/link";
import { motion } from "framer-motion";
import { cn } from "@/lib/cn";

interface BrandLogoProps {
  size?: "sm" | "md" | "lg" | "xl";
  variant?: "icon-only" | "icon-text";
  priority?: boolean;
  className?: string;
  href?: string;
  showAnimation?: boolean;
}

const sizeMap = {
  sm: { icon: 24, text: "text-sm" },
  md: { icon: 32, text: "text-base" },
  lg: { icon: 48, text: "text-lg" },
  xl: { icon: 64, text: "text-xl" },
};

export function BrandLogo({
  size = "md",
  variant = "icon-text",
  priority = false,
  className,
  href = "/",
  showAnimation = false,
}: BrandLogoProps) {
  const dimensions = sizeMap[size];
  const logoPath = "/brand/logo.png"; // Update this path when logo is added

  const content = (
    <div className={cn("flex items-center gap-3", className)}>
      <motion.div
        className="relative flex-shrink-0"
        style={{ width: dimensions.icon, height: dimensions.icon }}
        animate={showAnimation ? { y: [0, -4, 0] } : {}}
        transition={{ duration: 6, repeat: Infinity, ease: "easeInOut" }}
      >
        <Image
          src={logoPath}
          alt="Geophysics OS"
          width={dimensions.icon}
          height={dimensions.icon}
          priority={priority}
          className="object-contain"
          onError={(e) => {
            // Fallback to placeholder if image doesn't exist yet
            const target = e.target as HTMLImageElement;
            target.style.display = "none";
            const fallback = target.parentElement?.querySelector(".logo-fallback");
            if (fallback) {
              (fallback as HTMLElement).style.display = "block";
            }
          }}
        />
        {/* Fallback placeholder if logo not found */}
        <div
          className="logo-fallback hidden relative h-full w-full overflow-hidden rounded-xl border border-white/10 bg-white/5"
          style={{ width: dimensions.icon, height: dimensions.icon }}
        >
          <div
            className="absolute inset-0 opacity-40"
            style={{ background: "radial-gradient(circle at 30% 30%, rgba(34,211,238,0.6), transparent 55%)" }}
          />
          <div
            className="absolute inset-0 opacity-40"
            style={{ background: "radial-gradient(circle at 70% 40%, rgba(124,58,237,0.6), transparent 55%)" }}
          />
        </div>
      </motion.div>

      {variant === "icon-text" && (
        <div>
          <div className={cn("font-semibold tracking-wide text-white/95", dimensions.text)}>
            Geophysics OS
          </div>
          {size === "lg" || size === "xl" ? (
            <div className="text-xs text-white/60 mt-0.5">
              Field data to defensible reports—end to end.
            </div>
          ) : null}
        </div>
      )}
    </div>
  );

  if (href) {
    return (
      <Link href={href} className="inline-block">
        {content}
      </Link>
    );
  }

  return content;
}

