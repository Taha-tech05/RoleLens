"use client";
import { useState } from "react";
import { API } from "@/lib/api";

// The test dashboards and the API docs, embedded so everything is reachable from this one app.
// Ports match the root `npm run dev` script (A: 3001, B: 5002, API: 8000).
const SITES = [
  { id: "a", label: "Dashboard A (clinic)", url: "http://localhost:3001",
    hint: "Patient sara@example.com / patient123 · Doctor lina@clinic.example / doctor123" },
  { id: "b", label: "Dashboard B (course)", url: "http://localhost:5002",
    hint: "Student s.ahmed · Teacher t.khan · password password123" },
  { id: "api", label: "API docs", url: `${API}/docs`, hint: "FastAPI / OpenAPI for the research backend" },
] as const;

export default function Dashboards() {
  const [active, setActive] = useState<(typeof SITES)[number]["id"]>("a");
  const site = SITES.find(s => s.id === active)!;
  return (
    <>
      <div className="eyebrow">Target Environments</div>
      <h1>Dashboards</h1>
      <div className="buttons" role="tablist" aria-label="Embedded sites">
        {SITES.map(s => (
          <button
            key={s.id}
            role="tab"
            aria-selected={active === s.id}
            onClick={() => setActive(s.id)}
          >
            {s.label}
          </button>
        ))}
        <a href={site.url} target="_blank" rel="noreferrer" className="btn gold" style={{ marginLeft: "auto" }}>
          Open in new tab ↗
        </a>
      </div>
      <p className="hint">
        {site.hint}. If the frame is blank, start the whole stack with <code>npm run dev</code> from the repository root.
      </p>
      <div className="cinema-frame" style={{ marginTop: 16 }}>
        <div className="cinema-bar">
          <div className="cinema-dots" aria-hidden="true">
            <span /><span /><span />
          </div>
          <span className="mono" style={{ color: "var(--muted-on-dark)" }}>{site.url}</span>
          <span className="tag gold">{site.label}</span>
        </div>
        <iframe
          key={site.id}
          src={site.url}
          title={site.label}
          style={{ width: "100%", height: "72vh", border: "none", display: "block", background: "#fff" }}
        />
      </div>
    </>
  );
}
