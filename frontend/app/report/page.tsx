import Link from "next/link";
import { findings } from "@/lib/mock";
import type { Finding } from "@/lib/types";

const SECTIONS: { category: Finding["category"]; title: string; note?: string }[] = [
  { category: "usability", title: "Usability problems" },
  { category: "accessibility", title: "Accessibility violations",
    note: "From axe-core automated rules, which cover only part of WCAG. This report is not a compliance statement." },
  { category: "functional", title: "Functional defects" },
];
const SOURCE: Record<Finding["source"], string> = { agent: "Agent-found", ux_agent: "UX critique", axe: "axe-core", detector: "Deterministic check" };

export default function Report() {
  return (
    <>
      <h1>Report</h1>
      {SECTIONS.map(s => {
        const items = findings.filter(f => f.category === s.category).sort((a, b) => b.severity - a.severity);
        return (
          <section key={s.category} className="panel">
            <h2>{s.title} ({items.length})</h2>
            {s.note && <p className="hint">{s.note}</p>}
            {items.length === 0 && <p>None found.</p>}
            {items.map(f => (
              <article key={f.finding_id} className="card finding">
                <div className="tags">
                  <span className={`sev s${f.severity}`}>Severity {f.severity}</span>
                  <span className="tag">{SOURCE[f.source]}</span>
                  <span className="tag">{f.role}</span>
                  {f.evidence.needs_review === true && <span className="tag warn">Needs review</span>}
                </div>
                <h3>{String(f.evidence.issue_type)} on {f.page}</h3>
                <p className="mono">{f.element}</p>
                {f.recommendation && <p><b>Recommendation:</b> {f.recommendation}</p>}
                <Link href={`/review?finding=${f.finding_id}`} aria-label={`Review and replay ${f.finding_id}`}>Review and replay</Link>
              </article>
            ))}
          </section>
        );
      })}
    </>
  );
}
