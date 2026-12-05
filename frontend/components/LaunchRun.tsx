"use client";
import { useEffect, useState } from "react";
import { api, post } from "@/lib/api";

// Launch an experiment from the UI (assignment B2: end-to-end through the real frontend, backend, agents and data stores).
// POST /experiments/launch builds the run matrix from the loaded tasks and confirmed personas and starts it in the background;
// the panel then polls GET /experiments/{id} for progress and cost.
type Options = {
  dashboards: Record<string, { roles: Record<string, number>; personas: number }>;
  model: string; provider: string; step_budget: number; cost_cap_usd: number; persona_config: string; frozen: boolean;
};
type Status = { experiment_id: string; status: string; run_counts: Record<string, number>; cost_so_far: number | null };

export function LaunchRun() {
  const [opts, setOpts] = useState<Options | null>(null);
  const [err, setErr] = useState("");
  const [dash, setDash] = useState("");
  const [name, setName] = useState("ui-run");
  const [limit, setLimit] = useState("10");
  const [reps, setReps] = useState("1");
  const [busy, setBusy] = useState(false);
  const [eid, setEid] = useState<string | null>(null);
  const [status, setStatus] = useState<Status | null>(null);

  useEffect(() => {
    api<Options>("/experiments/options").then(o => { setOpts(o); setDash(Object.keys(o.dashboards)[0] ?? ""); }).catch(e => setErr(String(e)));
  }, []);

  useEffect(() => {
    if (!eid) return;
    const t = setInterval(() => api<Status>(`/experiments/${eid}`).then(setStatus).catch(() => undefined), 3000);
    return () => clearInterval(t);
  }, [eid]);

  async function start() {
    setBusy(true); setErr("");
    try {
      const r = await post<{ experiment_id: string; planned_runs: number }>("/experiments/launch", {
        dashboards: [dash], name, repetitions: Number(reps), pilot_limit: limit === "all" ? null : Number(limit),
      });
      setEid(r.experiment_id); setStatus(null);
    } catch (e) { setErr(String(e)); } finally { setBusy(false); }
  }

  const c = status?.run_counts ?? {};
  const done = (c.completed ?? 0) + (c.failed ?? 0);
  const total = Object.values(c).reduce((a, b) => a + b, 0);
  return (
    <div className="panel">
      <h2>Start a run batch</h2>
      {!opts && !err && <p className="hint">Loading options…</p>}
      {opts && (
        <>
          <p className="hint">
            Model <span className="mono">{opts.model}</span> · {opts.step_budget} steps per run · spend cap ${opts.cost_cap_usd} per experiment ·
            Persona Engine <span className="mono">{opts.persona_config}</span> {opts.frozen ? "(frozen)" : "(not frozen: pilots only)"}
          </p>
          <fieldset className="row">
            <label>Dashboard
              <select value={dash} onChange={e => setDash(e.target.value)}>
                {Object.entries(opts.dashboards).map(([k, v]) => <option key={k} value={k}>{k} ({Object.keys(v.roles).length} roles, {v.personas} personas)</option>)}
              </select>
            </label>
            <label>Experiment name
              <input value={name} onChange={e => setName(e.target.value.replace(/[^A-Za-z0-9._-]/g, ""))} />
            </label>
            <label>Runs
              <select value={limit} onChange={e => setLimit(e.target.value)}>
                <option value="5">5 (smoke test)</option><option value="10">10 (pilot)</option><option value="25">25</option>
                <option value="all" disabled={!opts.frozen}>full design</option>
              </select>
            </label>
            <label>Repetitions
              <select value={reps} onChange={e => setReps(e.target.value)}><option>1</option><option>2</option><option>3</option></select>
            </label>
          </fieldset>
          <div className="buttons"><button onClick={start} disabled={busy || !dash || !name}>{busy ? "Starting…" : "Start"}</button></div>
        </>
      )}
      {err && <p role="alert">{err}</p>}
      {eid && (
        <div className="card" aria-live="polite">
          <strong className="mono">{eid}</strong> · status {status?.status ?? "starting"} · {done}/{total || "?"} runs finished ·
          cost so far ${(status?.cost_so_far ?? 0).toFixed(4)}
          {total > 0 && <progress value={done} max={total} style={{ width: "100%", display: "block", marginTop: 6 }} />}
        </div>
      )}
    </div>
  );
}
