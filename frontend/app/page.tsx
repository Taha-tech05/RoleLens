import Link from "next/link";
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
    desc: "Inspect Clinic (A), Course (B), and FastAPI docs inside a unified dark cinema viewport.",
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
      <section className="panel" style={{ padding: "32px 28px", marginBottom: 24 }}>
        <div className="eyebrow">Cinematic Usability Telemetry</div>
        <h1 style={{ maxWidth: 680 }}>
          See your dashboard through every role&apos;s eyes.
        </h1>
        <p className="hint" style={{ maxWidth: 640, fontSize: 15.5, color: "var(--ink-soft)" }}>
          RoleLens simulates real users across literacy levels, digital skill, and accessibility
          constraints — surfacing friction, masked controls, and broken flows before launch.
        </p>
        <div className="buttons" style={{ marginTop: 18 }}>
          <Link href="/setup" className="btn">Launch Setup →</Link>
          <Link href="/report" className="btn" style={{ background: "rgba(15, 23, 42, 0.8)", borderColor: "var(--line-bright)" }}>
            View Findings
          </Link>
        </div>
      </section>

      <div className="cols">
        {MODULES.map(m => (
          <Link key={m.href} href={m.href} style={{ textDecoration: "none", display: "block" }}>
            <TiltCard className="panel" intensity={7}>
              <div className="eyebrow" style={{ marginBottom: 6 }}>{m.step}</div>
              <h2 style={{ marginBottom: 8 }}>{m.title}</h2>
              <p className="hint" style={{ margin: 0 }}>{m.desc}</p>
            </TiltCard>
          </Link>
        ))}
      </div>
    </>
  );
}
