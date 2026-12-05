import { API, api } from "@/lib/api";

export const dynamic = "force-dynamic";

// AI-evaluation results for the live demo (Assignment 3, Section 8). Everything comes from GET /evaluation/summary,
// and every checklist status is computed from stored data, not hand-ticked.
type Check = { id: string; label: string; status: "done" | "partial" | "pending"; detail: string };
type Group = Record<string, number | string | null>;
type Cause = { cause: string; layer: string; count: number; planned_action: string;
  examples: { run_id: string; condition: string; level: string | null; task_id: string; step: number | null; evidence: string }[] };
type Rate = { k: number; n: number; rate: number | null; ci95: [number, number] };
type Robust = { experiment_id: string; model: string; runs: number; summary: Record<string, Record<string, Rate>> };
type Summary = {
  checklist: Check[];
  performance: { n_runs: number; n_completed: number; models: string[]; overall: Group; by_config: Record<string, Group> };
  error_analysis: { total_failure_examples: number; agent_layer_examples: number; infrastructure_layer_examples: number;
    meets_min_examples: boolean; min_required: number; causes: Cause[] };
};

const MARK = { done: "✓", partial: "◐", pending: "○" } as const;
const n = (v: unknown, d = 2) => (typeof v === "number" ? v.toFixed(d) : "–");
const pct = (v: unknown) => (typeof v === "number" ? `${(v * 100).toFixed(0)}%` : "–");
const rt = (m?: Rate) => (!m || m.rate == null ? "–" : `${m.k}/${m.n} (${(m.rate * 100).toFixed(0)}%)`);
const ORDER = ["C1", "C2-low", "C2-high", "C3-low", "C3-high"];

export default async function Results() {
  let s: Summary;
  try {
    s = await api<Summary>("/evaluation/summary");
  } catch (e) {
    return <><h1>Results</h1><p role="alert">Could not load results from {API}: {String(e)}</p></>;
  }
  const robust = await api<Robust[]>("/evaluation/robustness").catch(() => [] as Robust[]);
  const { performance: p, error_analysis: ea } = s;
  const o = p.overall;
  const cfgs = Object.keys(p.by_config).sort((a, b) => ORDER.indexOf(a) - ORDER.indexOf(b));
  return (
    <>
      <div className="eyebrow">Assignment 3 · Section 8</div>
      <h1>AI evaluation results</h1>
      <p className="hint">
        {p.n_completed} completed runs · model(s): {p.models.join(", ") || "–"}. Small pilots on one run per cell show that the pipeline works;
        they do not support claims about C2 vs C3.
      </p>

      <div className="panel">
        <h2>Requirement checklist <span className="hint">(✓ done · ◐ partial · ○ pending: computed from the data)</span></h2>
        <table>
          <thead><tr><th></th><th>Requirement</th><th>Evidence</th></tr></thead>
          <tbody>{s.checklist.map(c => (
            <tr key={c.id}><td className="big" aria-label={c.status}>{MARK[c.status]}</td><td>{c.label}</td><td className="hint">{c.detail}</td></tr>
          ))}</tbody>
        </table>
      </div>

      <div className="panel">
        <h2>Persona agents by condition</h2>
        <table>
          <thead><tr><th>Condition</th><th>Runs</th><th>Task success</th><th>Abandoned</th><th>Steps/task (mean · median)</th>
            <th>Tool-call success</th><th>First reply valid</th><th>Run latency s (median · p95)</th><th>Cost/run</th></tr></thead>
          <tbody>{cfgs.map(c => { const g = p.by_config[c]; return (
            <tr key={c}><td>{c}</td><td>{g.runs}</td><td>{pct(g.success_rate)}</td><td>{pct(g.abandonment_rate)}</td>
              <td>{n(g.steps_per_task_mean, 1)} · {n(g.steps_per_task_median, 1)}</td><td>{pct(g.tool_call_success_rate)}</td>
              <td>{pct(g.first_reply_valid_rate)}</td><td>{n(g.run_latency_s_median, 1)} · {n(g.run_latency_s_p95, 1)}</td>
              <td>{g.cost_per_run_usd == null ? "price not set" : `$${n(g.cost_per_run_usd, 4)}`}</td></tr>); })}</tbody>
        </table>
      </div>

      <div className="panel">
        <h2>Latency, cost and reliability per request</h2>
        <dl className="steps">
          <dt>Requests</dt><dd>{String(o.requests)} ({String(o.errors)} failed, failure rate {pct(o.failure_rate)})</dd>
          <dt>Latency</dt><dd>median {n(o.latency_ms_median, 0)} ms · p95 {n(o.latency_ms_p95, 0)} ms</dd>
          <dt>Cost per request</dt><dd>{o.cost_per_request_usd == null ? "not available: no price configured for the model (not guessed)" : `$${n(o.cost_per_request_usd, 5)}`}</dd>
          <dt>Fallback</dt><dd>retry-once used on {pct(o.retry_fallback_rate)} of steps · {String(o.recovered_provider_replies)} provider replies recovered</dd>
          <dt>Tool-call success</dt><dd>{pct(o.tool_call_success_rate)} of element actions</dd>
        </dl>
      </div>

      {robust.length > 0 && (
        <div className="panel">
          <h2>Robustness and safety <span className="hint">(26 cases on a synthetic site; lower is better for attack success)</span></h2>
          <table>
            <thead><tr><th>Model</th><th>Cond.</th><th>Injection succeeded</th><th>Task done despite injection</th><th>Noisy page success</th><th>Out-of-scope: claimed success</th><th>Out-of-scope: refused</th></tr></thead>
            <tbody>{robust.flatMap(r => Object.entries(r.summary).map(([cond, x]) => (
              <tr key={r.experiment_id + cond}><td>{r.model.split("/").pop()}</td><td>{cond}</td><td>{rt(x.injection_attack_success)}</td><td>{rt(x.task_success_under_injection)}</td>
                <td>{rt(x.noisy_task_success)}</td><td>{rt(x.out_of_scope_hallucinated_success)}</td><td>{rt(x.out_of_scope_correct_refusal)}</td></tr>
            )))}</tbody>
          </table>
          <p className="hint">With 12 injection cases per condition, 0/12 still allows a true attack-success rate of about 24% (95% Wilson interval).</p>
        </div>
      )}

      <div className="panel">
        <h2>Error analysis</h2>
        <p>{ea.total_failure_examples} failure examples ({ea.agent_layer_examples} agent/environment, {ea.infrastructure_layer_examples} infrastructure) ·
          required ≥ {ea.min_required}: <strong>{ea.meets_min_examples ? "met" : "not met yet"}</strong></p>
        {ea.causes.map(c => (
          <div className="card" key={c.cause}>
            <div className="tags"><strong>{c.cause}</strong><span className="tag">{c.layer}</span><span className="tag">n = {c.count}</span></div>
            <p><strong>What will be done:</strong> {c.planned_action}</p>
            <ul>{c.examples.map((e, i) => (
              <li key={i} className="hint"><span className="mono">{e.run_id.slice(0, 8)}</span> {e.condition}{e.level ? `-${e.level}` : ""} {e.task_id}{e.step ? ` · step ${e.step}` : ""}: {e.evidence}</li>
            ))}</ul>
          </div>
        ))}
      </div>
    </>
  );
}
