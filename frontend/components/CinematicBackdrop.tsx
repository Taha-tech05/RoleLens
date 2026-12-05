"use client";
import { useEffect, useRef } from "react";

type WaveLayer = {
  amp: number;
  freq: number;
  speed: number;
  yOffset: number;
  phase: number;
  stroke: string;
  fill: string;
  lineWidth: number;
};

const WAVES: WaveLayer[] = [
  {
    amp: 42,
    freq: 0.0022,
    speed: 0.0045,
    yOffset: 0.34,
    phase: 0.4,
    stroke: "rgba(207, 169, 99, 0.28)",
    fill: "rgba(235, 220, 185, 0.16)",
    lineWidth: 1.4,
  },
  {
    amp: 34,
    freq: 0.0028,
    speed: -0.0038,
    yOffset: 0.46,
    phase: 1.7,
    stroke: "rgba(184, 143, 68, 0.24)",
    fill: "rgba(247, 240, 223, 0.22)",
    lineWidth: 1.2,
  },
  {
    amp: 28,
    freq: 0.0033,
    speed: 0.0032,
    yOffset: 0.58,
    phase: 3.1,
    stroke: "rgba(17, 17, 20, 0.09)",
    fill: "rgba(255, 255, 255, 0.28)",
    lineWidth: 1,
  },
  {
    amp: 48,
    freq: 0.0018,
    speed: -0.0028,
    yOffset: 0.72,
    phase: 4.5,
    stroke: "rgba(207, 169, 99, 0.34)",
    fill: "rgba(235, 220, 185, 0.14)",
    lineWidth: 1.5,
  },
  {
    amp: 24,
    freq: 0.0039,
    speed: 0.005,
    yOffset: 0.84,
    phase: 0.9,
    stroke: "rgba(17, 17, 20, 0.07)",
    fill: "rgba(241, 237, 228, 0.35)",
    lineWidth: 1,
  },
];

export function CinematicBackdrop() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const prefersReduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let width = (canvas.width = window.innerWidth);
    let height = (canvas.height = window.innerHeight);

    const mouse = { x: 0, y: 0, tx: 0, ty: 0 };
    const onMove = (e: MouseEvent) => {
      mouse.tx = (e.clientX / width - 0.5) * 2;
      mouse.ty = (e.clientY / height - 0.5) * 2;
    };
    const onResize = () => {
      width = canvas.width = window.innerWidth;
      height = canvas.height = window.innerHeight;
    };
    window.addEventListener("mousemove", onMove, { passive: true });
    window.addEventListener("resize", onResize);

    let tick = 0;
    let raf = 0;

    const draw = () => {
      ctx.clearRect(0, 0, width, height);

      mouse.x += (mouse.tx - mouse.x) * 0.035;
      mouse.y += (mouse.ty - mouse.y) * 0.035;

      if (!prefersReduced) tick += 1;

      // Subtle champagne-gold contour ribbon waves
      for (const w of WAVES) {
        const baseY = height * w.yOffset + mouse.y * 14;
        const shift = tick * w.speed + w.phase + mouse.x * 0.25;

        ctx.beginPath();
        ctx.moveTo(0, height);
        for (let x = 0; x <= width; x += 14) {
          const y =
            baseY +
            Math.sin(x * w.freq + shift) * w.amp +
            Math.cos(x * w.freq * 0.55 - shift * 0.7) * (w.amp * 0.45);
          ctx.lineTo(x, y);
        }
        ctx.lineTo(width, height);
        ctx.closePath();
        ctx.fillStyle = w.fill;
        ctx.fill();

        // Crisp hairline crest
        ctx.beginPath();
        for (let x = 0; x <= width; x += 14) {
          const y =
            baseY +
            Math.sin(x * w.freq + shift) * w.amp +
            Math.cos(x * w.freq * 0.55 - shift * 0.7) * (w.amp * 0.45);
          if (x === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.strokeStyle = w.stroke;
        ctx.lineWidth = w.lineWidth;
        ctx.stroke();
      }

      if (!prefersReduced) {
        raf = requestAnimationFrame(draw);
      }
    };

    draw();
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("mousemove", onMove);
      window.removeEventListener("resize", onResize);
    };
  }, []);

  return (
    <div className="wave-bg" aria-hidden="true">
      <canvas ref={canvasRef} className="wave-canvas" />
      <div className="wave-vignette" />
    </div>
  );
}
