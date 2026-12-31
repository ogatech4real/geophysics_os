"use client";

import { motion } from "framer-motion";

interface FlowLinesProps {
  direction?: "horizontal" | "vertical" | "diagonal";
  count?: number;
}

export function FlowLines({ direction = "diagonal", count = 3 }: FlowLinesProps) {
  const paths = Array.from({ length: count }).map((_, i) => {
    const offset = (i / count) * 100;
    let d = "";

    if (direction === "horizontal") {
      d = `M 0 ${offset} L 100 ${offset}`;
    } else if (direction === "vertical") {
      d = `M ${offset} 0 L ${offset} 100`;
    } else {
      d = `M ${offset} 0 L ${100 + offset} 100`;
    }

    return { d, delay: i * 0.3, key: i };
  });

  return (
    <div className="pointer-events-none absolute inset-0 overflow-hidden">
      <svg className="h-full w-full" viewBox="0 0 100 100" preserveAspectRatio="none">
        {paths.map((path) => (
          <motion.path
            key={path.key}
            d={path.d}
            stroke="rgba(34,211,238,0.15)"
            strokeWidth="0.5"
            fill="none"
            strokeDasharray="2,4"
            initial={{ strokeDashoffset: "6", opacity: 0 }}
            animate={{ strokeDashoffset: "0", opacity: 1 }}
            transition={{
              duration: 3,
              delay: path.delay,
              repeat: Infinity,
              repeatType: "loop",
              ease: "linear",
            }}
          />
        ))}
      </svg>
    </div>
  );
}

