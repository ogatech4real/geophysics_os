"use client";

import { useEffect, useRef } from "react";
import { motion } from "framer-motion";

interface WaveformBackgroundProps {
  intensity?: "low" | "medium" | "high";
  color?: string;
}

export function WaveformBackground({ intensity = "medium", color = "rgba(34,211,238,0.15)" }: WaveformBackgroundProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const width = canvas.width = canvas.offsetWidth;
    const height = canvas.height = canvas.offsetHeight;

    let time = 0;
    const amplitude = intensity === "high" ? 40 : intensity === "medium" ? 25 : 15;
    const frequency = 0.02;
    const speed = 0.05;

    function draw() {
      if (!ctx) return;
      ctx.clearRect(0, 0, width, height);
      ctx.strokeStyle = color;
      ctx.lineWidth = 2;

      // Draw multiple waveform layers
      for (let layer = 0; layer < 3; layer++) {
        ctx.beginPath();
        const layerTime = time + layer * 0.5;
        const layerAmplitude = amplitude * (1 - layer * 0.3);
        const layerColor = color.replace("0.15", String(0.15 - layer * 0.05));

        ctx.strokeStyle = layerColor;

        for (let x = 0; x < width; x += 2) {
          const y =
            height / 2 +
            Math.sin(x * frequency + layerTime) * layerAmplitude +
            Math.sin(x * frequency * 2 + layerTime * 1.5) * (layerAmplitude * 0.5);

          if (x === 0) {
            ctx.moveTo(x, y);
          } else {
            ctx.lineTo(x, y);
          }
        }

        ctx.stroke();
      }

      time += speed;
      requestAnimationFrame(draw);
    }

    draw();
  }, [intensity, color]);

  return (
    <canvas
      ref={canvasRef}
      className="pointer-events-none absolute inset-0 opacity-60"
      style={{ mixBlendMode: "screen" }}
    />
  );
}

