import { TiltCard } from "@/components/TiltCard";
import { comparison } from "@/lib/mock";
import type { Finding } from "@/lib/types";

function List({ title, items, accent }: { title: string; items: Finding[]; accent: string }) {
  return (
    <section className="panel" style={{ borderTop: `3px solid ${accent}` }}>
      <h2>{title} <span className="tag gold">{items.length}</span></h2>
      {items.length === 0 ? <p className="hint">None.</p> : (
        <ul className="clean-list">
          {items.map(f => (
            <li key={f.fingerprint}>
              <b>{f.issue_type}</b> on <span style={{ color: "var(--ink)" }}>{f.page}</span>{" "}
              <span className="mono" style={{ color: "var(--gold-700)" }}>{f.element}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

export default function Compare() {
  const { before, after } = comparison.task_success;
  const beforePct = Math.round(before * 100);
  const afterPct = Math.round(after * 100);
  const delta = afterPct - beforePct;

  return (
    <>
      <div className="eyebrow">Iteration Diff</div>
      <h1>Before / after</h1>
      <p className="hint">Sample data: this page switches to real runs once the run-diff API (T8) is available.</p>
      <p className="hint">
        Run <code>{comparison.before_run}</code> compared with <code>{comparison.after_run}</code>. Issues are matched by fingerprint (role, task, page, element, issue type).
      </p>

      <TiltCard className="panel" intensity={3}>
        <div className="tags" style={{ justifyContent: "space-between" }}>
          <span className="eyebrow" style={{ margin: 0 }}>Task Success Delta</span>
          <span className="status success">{delta >= 0 ? "+" : ""}{delta} percentage points</span>
        </div>
        <p className="big">
          {beforePct}% → <span style={{ color: "var(--emerald)" }}>{afterPct}%</span>
        </p>
        <div className="cols" style={{ marginTop: 14 }}>
          <div>
            <div className="kpi-label" style={{ marginBottom: 6 }}>Before ({beforePct}%)</div>
            <div className="progress-track">
              <div className="progress-fill" style={{ width: `${beforePct}%`, background: "var(--muted)" }} />
            </div>
          </div>
          <div>
            <div className="kpi-label" style={{ marginBottom: 6 }}>After ({afterPct}%)</div>
            <div className="progress-track">
              <div className="progress-fill" style={{ width: `${afterPct}%` }} />
            </div>
          </div>
        </div>
      </TiltCard>

      <List title="Resolved" items={comparison.resolved} accent="var(--emerald)" />
      <List title="Still present" items={comparison.still_present} accent="var(--amber)" />
      <List title="New" items={comparison.new} accent="var(--rose)" />
    </>
  );
}
