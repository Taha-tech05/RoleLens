import Link from "next/link";
import type { CSSProperties } from "react";
import { HeroLensVisual } from "@/components/HeroLensVisual";
import { TiltCard } from "@/components/TiltCard";

const MODULES = [
  {
    href: "/setup",
    step: "01 / CONFIG",
    title: "Audit Setup",
    desc: "Register target dashboards, role credentials, literacy profiles, and expected task outcomes.",
  },
  {
    href: "/dashboards",
    step: "02 / TARGETS",
    title: "Live Dashboards",
    desc: "Inspect Clinic (A), Course (B), and FastAPI docs inside a unified high-contrast viewport.",
  },
  {
    href: "/persona-engine",
    step: "03 / PERCEPTION",
    title: "Persona Engine",
    desc: "Preview how low, medium, and high literacy agents perceive raw HTML and masked controls.",
  },
  {
    href: "/runs",
    step: "04 / TELEMETRY",
    title: "Experiment Runs",
    desc: "Track active and completed agent sessions, step counts, abandonment, and token cost.",
  },
  {
    href: "/report",
    step: "05 / FINDINGS",
    title: "Audit Report",
    desc: "Triage severity-ranked usability, accessibility, and functional defects across roles.",
  },
  {
    href: "/review",
    step: "06 / REPLAY",
    title: "Trace Replay & Verdict",
    desc: "Scrub step-by-step screenshots, agent reasoning, AI recommendations, and human labels.",
  },
  {
    href: "/compare",
    step: "07 / DIFF",
    title: "Before / After",
    desc: "Measure task-success delta and fingerprint-matched regressions across audit iterations.",
  },
];

export default function Home() {
  return (
    <>
      <section className="hero-dark reveal" style={{ "--i": 0 } as CSSProperties}>
        <div className="hero-grid">
          <div>
            <div className="eyebrow">Persona-Driven Usability Telemetry</div>
            <h1>
              See your dashboard{" "}
              <span className="gold-shimmer">through every role&apos;s eyes.</span>
            </h1>
            <p className="hint" style={{ maxWidth: 560, fontSize: 15.5 }}>
              RoleLens simulates real users across literacy levels, digital skill, and
              accessibility constraints — surfacing friction, masked controls, and broken flows
              before launch.
            </p>
            <div className="buttons" style={{ marginTop: 22 }}>
              <Link href="/setup" className="btn gold">Launch Setup →</Link>
              <Link href="/report" className="btn secondary">
                View Findings
              </Link>
            </div>
            <div className="hero-metrics">
              <div className="hero-metric">
                <span className="hero-metric-dot" />
                <span>Low / Med / High Literacy</span>
              </div>
              <div className="hero-metric">
                <span className="hero-metric-dot" />
                <span>axe-core + Agent Audits</span>
              </div>
              <div className="hero-metric">
                <span className="hero-metric-dot" />
                <span>Step-by-Step Replay</span>
              </div>
            </div>
          </div>

          <HeroLensVisual />
        </div>
      </section>

      <nav className="pipeline-strip reveal" style={{ "--i": 1 } as CSSProperties} aria-label="Audit workflow">
        {MODULES.map((m, idx) => (
          <span key={m.href} style={{ display: "inline-flex", alignItems: "center", gap: 8 }}>
            <Link href={m.href} className="pipeline-step">
              <span>{m.step.split(" / ")[0]}</span>
              <span>{m.title}</span>
            </Link>
            {idx < MODULES.length - 1 && <span className="pipeline-arrow" aria-hidden="true">→</span>}
          </span>
        ))}
      </nav>

      <div className="cols">
        {MODULES.map((m, idx) => (
          <Link
            key={m.href}
            href={m.href}
            className="reveal"
            style={{ textDecoration: "none", display: "block", "--i": idx + 2 } as CSSProperties}
          >
            <TiltCard className="panel module-card" intensity={3}>
              <div>
                <div className="eyebrow" style={{ marginBottom: 6 }}>{m.step}</div>
                <h2 style={{ marginBottom: 8 }}>{m.title}</h2>
                <p className="hint" style={{ margin: 0 }}>{m.desc}</p>
              </div>
              <div className="module-foot">
                <span>Open module</span>
                <span className="module-arrow" aria-hidden="true">→</span>
              </div>
            </TiltCard>
          </Link>
        ))}
      </div>
    </>
  );
}
