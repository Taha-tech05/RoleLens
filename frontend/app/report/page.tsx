import Link from "next/link";
import { API, SEVERITY_RANK, api } from "@/lib/api";
import type { Finding } from "@/lib/types";

const SECTIONS: { category: Finding["category"]; title: string; note?: string }[] = [
  { category: "usability", title: "Usability problems" },
  { category: "accessibility", title: "Accessibility violations",
    note: "From axe-core automated rules, which cover only part of WCAG. This report is not a compliance statement." },
  { category: "functional", title: "Functional defects" },
];
const SOURCE: Record<Finding["source"], string> = { agent: "Agent-found", ux_agent: "UX critique", axe: "axe-core", detector: "Deterministic check" };

export const dynamic = "force-dynamic";

const rank = (f: Finding) => SEVERITY_RANK[f.severity ?? ""] ?? 0;
const ev = (f: Finding) => (f.evidence && typeof f.evidence === "object" ? f.evidence : {});

export default async function Report() {
  let findings: Finding[];
  try {
    findings = await api<Finding[]>("/findings");
  } catch (e) {
    return (
      <>
        <div className="eyebrow">Audit Synthesis</div>
        <h1>Report</h1>
        <p role="alert">Could not load findings from {API}: {String(e)}</p>
      </>
    );
  }
  const criticalCount = findings.filter(f => rank(f) === 4).length;
  const highCount = findings.filter(f => rank(f) === 3).length;

  return (
    <>
      <div className="eyebrow">Audit Synthesis</div>
      <h1>Report</h1>
      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-label">Total Findings</div>
          <div className="kpi-value">{findings.length}</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Critical</div>
          <div className="kpi-value" style={{ color: "var(--rose)" }}>{criticalCount}</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">High Severity</div>
          <div className="kpi-value" style={{ color: "#c2410c" }}>{highCount}</div>
        </div>
      </div>

      {SECTIONS.map(s => {
        const items = findings.filter(f => f.category === s.category).sort((a, b) => rank(b) - rank(a));
        return (
          <section key={s.category} className="panel">
            <h2>{s.title} <span className="tag gold">{items.length}</span></h2>
            {s.note && <p className="hint">{s.note}</p>}
            {items.length === 0 && <p className="hint">None found.</p>}
            {items.map(f => {
              const r = rank(f);
              return (
                <article key={f.finding_id} className={`card finding sev-${r}`}>
                  <div className="tags">
                    <span className={`sev s${r}`}>Severity {f.severity ?? "unrated"}</span>
                    <span className="tag">{SOURCE[f.source]}</span>
                    <span className="tag">{f.role ?? "any role"}</span>
                    {ev(f).needs_review === true && <span className="tag warn">Needs review</span>}
                  </div>
                  <h3>{f.issue_type ?? "Issue"} on {f.page}</h3>
                  <p className="mono" style={{ color: "var(--muted)" }}>{f.element}</p>
                  <Link href={`/review?finding=${f.finding_id}`} aria-label={`Review and replay ${f.finding_id}`}>
                    Review and replay →
                  </Link>
                </article>
              );
            })}
          </section>
        );
      })}
    </>
  );
}
