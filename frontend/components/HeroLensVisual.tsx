"use client";
import { useRef } from "react";

export function HeroLensVisual() {
  const stageRef = useRef<HTMLDivElement | null>(null);

  const onMove = (e: React.MouseEvent<HTMLDivElement>) => {
    const el = stageRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const rx = (0.5 - (e.clientY - rect.top) / rect.height) * 10;
    const ry = ((e.clientX - rect.left) / rect.width - 0.5) * 10;
    el.style.transform = `perspective(800px) rotateX(${rx.toFixed(2)}deg) rotateY(${ry.toFixed(2)}deg)`;
  };

  const onLeave = () => {
    if (stageRef.current) {
      stageRef.current.style.transform = "perspective(800px) rotateX(0deg) rotateY(0deg)";
    }
  };

  return (
    <div
      className="lens-wrap"
      onMouseMove={onMove}
      onMouseLeave={onLeave}
      aria-hidden="true"
    >
      <div ref={stageRef} className="lens-stage">
        {/* Outer rotating champagne-gold orbital ring */}
        <div className="lens-ring lens-ring-outer" />
        {/* Counter-rotating inner dashed ring */}
        <div className="lens-ring lens-ring-inner" />

        {/* Orbiting persona nodes */}
        <div className="lens-orbit">
          <span className="orbit-pill p1">Low Literacy</span>
          <span className="orbit-pill p2">Motor / Vision</span>
          <span className="orbit-pill p3">Power User</span>
        </div>

        {/* Central glass lens inspecting a mini dashboard wireframe */}
        <div className="lens-core">
          <div className="lens-scan" />
          <div className="mini-ui">
            <div className="mini-bar">
              <span /><span /><span />
            </div>
            <div className="mini-row w-70" />
            <div className="mini-grid">
              <div className="mini-box" />
              <div className="mini-box gold" />
            </div>
            <div className="mini-row w-50" />
          </div>
        </div>
      </div>
    </div>
  );
}
