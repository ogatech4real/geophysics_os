"use client";

import { useMemo } from "react";

export function TwinkleField() {
  const stars = useMemo(() => {
    // deterministic-ish scatter
    return Array.from({ length: 24 }).map((_, i) => {
      const left = (i * 37) % 100;
      const top = (i * 23) % 100;
      const size = 1 + ((i * 13) % 3);
      const delay = (i % 6) * 0.6;
      const duration = 4 + (i % 5);
      return { left, top, size, delay, duration, key: i };
    });
  }, []);

  return (
    <div className="pointer-events-none absolute inset-0 overflow-hidden">
      {stars.map((s) => (
        <span
          key={s.key}
          className="twinkle absolute rounded-full bg-white/60"
          style={{
            left: `${s.left}%`,
            top: `${s.top}%`,
            width: `${s.size}px`,
            height: `${s.size}px`,
            animationDelay: `${s.delay}s`,
            animationDuration: `${s.duration}s`,
          }}
        />
      ))}
    </div>
  );
}
