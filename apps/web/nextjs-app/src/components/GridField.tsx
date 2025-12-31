"use client";

import { motion } from "framer-motion";

interface GridFieldProps {
  density?: "low" | "medium" | "high";
  animated?: boolean;
}

export function GridField({ density = "medium", animated = true }: GridFieldProps) {
  const gridSize = density === "high" ? 40 : density === "medium" ? 60 : 100;
  const lines = Math.ceil(1000 / gridSize);

  return (
    <div className="pointer-events-none absolute inset-0 overflow-hidden">
      <svg className="h-full w-full" viewBox="0 0 1000 1000" preserveAspectRatio="xMidYMid slice">
        <defs>
          <pattern id="grid" width={gridSize} height={gridSize} patternUnits="userSpaceOnUse">
            <path
              d={`M ${gridSize} 0 L 0 0 0 ${gridSize}`}
              fill="none"
              stroke="rgba(255,255,255,0.03)"
              strokeWidth="1"
            />
          </pattern>
        </defs>
        <rect width="100%" height="100%" fill="url(#grid)" />
        {animated && (
          <>
            {/* Animated scan lines */}
            {[0, 1, 2].map((i) => (
              <motion.line
                key={i}
                x1="0"
                y1="0"
                x2="1000"
                y2="1000"
                stroke="rgba(34,211,238,0.1)"
                strokeWidth="2"
                initial={{ x1: -1000, y1: -1000, x2: 0, y2: 0 }}
                animate={{
                  x1: [0, 2000],
                  y1: [0, 2000],
                  x2: [1000, 3000],
                  y2: [1000, 3000],
                }}
                transition={{
                  duration: 8 + i * 2,
                  repeat: Infinity,
                  ease: "linear",
                  delay: i * 2.5,
                }}
              />
            ))}
          </>
        )}
      </svg>
    </div>
  );
}

