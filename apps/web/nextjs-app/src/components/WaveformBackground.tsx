"use client";

import { useEffect, useRef } from "react";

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
    // Null guard: ensure ctx exists before proceeding
    if (!ctx) return;

    // TypeScript now knows ctx is non-null after this point
    // Store in a const to help TypeScript understand it won't change
    const context: CanvasRenderingContext2D = ctx;

    let animationFrameId: number | null = null;
    let isActive = true;

    // Set canvas dimensions
    canvas.width = canvas.offsetWidth;
    canvas.height = canvas.offsetHeight;

    const width = canvas.width;
    const height = canvas.height;

    let time = 0;
    const amplitude = intensity === "high" ? 40 : intensity === "medium" ? 25 : 15;
    const frequency = 0.02;
    const speed = 0.05;

    const draw = () => {
      // Guard: ensure animation is still active
      if (!isActive) return;

      context.clearRect(0, 0, width, height);
      context.strokeStyle = color;
      context.lineWidth = 2;

      // Draw multiple waveform layers
      for (let layer = 0; layer < 3; layer++) {
        context.beginPath();
        const layerTime = time + layer * 0.5;
        const layerAmplitude = amplitude * (1 - layer * 0.3);
        const layerColor = color.replace("0.15", String(0.15 - layer * 0.05));

        context.strokeStyle = layerColor;

        for (let x = 0; x < width; x += 2) {
          const y =
            height / 2 +
            Math.sin(x * frequency + layerTime) * layerAmplitude +
            Math.sin(x * frequency * 2 + layerTime * 1.5) * (layerAmplitude * 0.5);

          if (x === 0) {
            context.moveTo(x, y);
          } else {
            context.lineTo(x, y);
          }
        }

        context.stroke();
      }

      time += speed;
      
      // Continue animation only if still active
      if (isActive) {
        animationFrameId = requestAnimationFrame(draw);
      }
    };

    // Start animation
    animationFrameId = requestAnimationFrame(draw);

    // Cleanup function
    return () => {
      isActive = false;
      if (animationFrameId !== null) {
        cancelAnimationFrame(animationFrameId);
      }
    };
  }, [intensity, color]);

  return (
    <canvas
      ref={canvasRef}
      className="pointer-events-none absolute inset-0 opacity-60"
      style={{ mixBlendMode: "screen" }}
    />
  );
}

