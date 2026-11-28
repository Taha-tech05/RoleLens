"use client";
import { useEffect, useRef } from "react";

type Vec3 = [number, number, number];

// Generates vertices and edges of a 3D geodesic/icosahedron-like orbital cage
function buildOrbitalMesh(): { verts: Vec3[]; edges: [number, number][] } {
  const phi = (1 + Math.sqrt(5)) / 2;
  const raw: Vec3[] = [
    [-1, phi, 0], [1, phi, 0], [-1, -phi, 0], [1, -phi, 0],
    [0, -1, phi], [0, 1, phi], [0, -1, -phi], [0, 1, -phi],
    [phi, 0, -1], [phi, 0, 1], [-phi, 0, -1], [-phi, 0, 1],
  ];
  const verts = raw.map(([x, y, z]) => {
    const len = Math.hypot(x, y, z);
    return [x / len, y / len, z / len] as Vec3;
  });
  const edges: [number, number][] = [];
  for (let i = 0; i < verts.length; i++) {
    for (let j = i + 1; j < verts.length; j++) {
      const d = Math.hypot(
        verts[i][0] - verts[j][0],
        verts[i][1] - verts[j][1],
        verts[i][2] - verts[j][2]
      );
      if (d < 1.15) edges.push([i, j]);
    }
  }
  return { verts, edges };
}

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

    // 3D particle starfield
    const particles = Array.from({ length: 85 }, () => ({
      x: (Math.random() - 0.5) * 2.6,
      y: (Math.random() - 0.5) * 2.2,
      z: Math.random() * 2 + 0.3,
      size: Math.random() * 1.6 + 0.6,
      hue: Math.random() > 0.45 ? "56, 189, 248" : "168, 85, 247",
    }));

    const { verts, edges } = buildOrbitalMesh();
    let angle = 0;
    let raf = 0;

    const project = (x: number, y: number, z: number, fov: number, cx: number, cy: number) => {
      const scale = fov / (fov + z);
      return { x: cx + x * scale, y: cy + y * scale, scale, z };
    };

    const draw = () => {
      ctx.clearRect(0, 0, width, height);

      mouse.x += (mouse.tx - mouse.x) * 0.04;
      mouse.y += (mouse.ty - mouse.y) * 0.04;

      if (!prefersReduced) angle += 0.0028;

      // Ambient volumetric lens glow
      const glowX = width * 0.78 + mouse.x * -32;
      const glowY = height * 0.24 + mouse.y * -24;
      const rad = ctx.createRadialGradient(glowX, glowY, 10, glowX, glowY, Math.max(width, height) * 0.45);
      rad.addColorStop(0, "rgba(56, 189, 248, 0.13)");
      rad.addColorStop(0.45, "rgba(168, 85, 247, 0.06)");
      rad.addColorStop(1, "rgba(4, 6, 12, 0)");
      ctx.fillStyle = rad;
      ctx.fillRect(0, 0, width, height);

      // Draw 3D floating particles
      const fov = 420;
      for (const p of particles) {
        if (!prefersReduced) {
          p.z -= 0.0018;
          if (p.z < 0.25) p.z = 2.3;
        }
        const px = (p.x - mouse.x * 0.16) * 520;
        const py = (p.y - mouse.y * 0.16) * 520;
        const proj = project(px, py, p.z * 320, fov, width * 0.5, height * 0.5);
        const alpha = Math.max(0.08, Math.min(0.75, 1.15 - p.z * 0.42));
        ctx.beginPath();
        ctx.arc(proj.x, proj.y, p.size * proj.scale * 1.4, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(${p.hue}, ${alpha})`;
        ctx.fill();
      }

      // Draw 3D rotating orbital lens mesh in upper-right background
      const radius = Math.min(width, height) * 0.22;
      const cx = width * 0.8 + mouse.x * -28;
      const cy = height * 0.27 + mouse.y * -22;
      const cosY = Math.cos(angle + mouse.x * 0.35);
      const sinY = Math.sin(angle + mouse.x * 0.35);
      const cosX = Math.cos(angle * 0.65 + mouse.y * 0.35);
      const sinX = Math.sin(angle * 0.65 + mouse.y * 0.35);

      const transformed = verts.map(([vx, vy, vz]) => {
        const x1 = vx * cosY - vz * sinY;
        const z1 = vx * sinY + vz * cosY;
        const y2 = vy * cosX - z1 * sinX;
        const z2 = vy * sinX + z1 * cosX;
        return project(x1 * radius, y2 * radius, z2 * radius + 240, 520, cx, cy);
      });

      ctx.lineWidth = 1;
      for (const [a, b] of edges) {
        const pa = transformed[a];
        const pb = transformed[b];
        const depthAlpha = Math.max(0.06, Math.min(0.32, (pa.scale + pb.scale) * 0.22));
        ctx.strokeStyle = `rgba(56, 189, 248, ${depthAlpha})`;
        ctx.beginPath();
        ctx.moveTo(pa.x, pa.y);
        ctx.lineTo(pb.x, pb.y);
        ctx.stroke();
      }

      for (const p of transformed) {
        ctx.beginPath();
        ctx.arc(p.x, p.y, 2.2 * p.scale, 0, Math.PI * 2);
        ctx.fillStyle = "rgba(186, 230, 253, 0.55)";
        ctx.fill();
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
    <div className="cinematic-bg" aria-hidden="true">
      <div className="cinematic-grid" />
      <canvas ref={canvasRef} className="cinematic-canvas" />
      <div className="cinematic-vignette" />
    </div>
  );
}
