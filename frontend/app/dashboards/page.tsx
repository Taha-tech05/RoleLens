"use client";
// Site workspace: pick one of your connected sites and see it live, its runs (new ones appear as they happen) and its report.
// Setup sends you here right after you launch (?site=...&exp=...). The built-in API docs stay one click away.
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";
import { API, api, post } from "@/lib/api";
import type { Finding, Run } from "@/lib/types";

type Dash = { name: string; label: string; base_url: string; up: boolean; roles: { role: string; has_login: boolean; username: string }[] };
type Exp = { status: string; run_counts: Record<string, number>; cost_so_far: number | null };
type Tab = "live" | "runs" | "report";
type RunRow = Run & { termination_reason?: string | null };

const pct = (n: number, d: number) => (d ? `${Math.round((100 * n) / d)}%` : "-");
const label = (r: Run) => (r.status === "completed" ? (r.abandoned ? "abandoned" : r.success ? "success" : "failure") : r.status);

function Workspace() {
  const router = useRouter();
  const params = useSearchParams();
  const [dashes, setDashes] = useState<Dash[] | null>(null);
  const [err, setErr] = useState("");
  const site = params.get("site") ?? "";
  const exp = params.get("exp") ?? "";
  const [tab, setTab] = useState<Tab>(exp ? "runs" : "live");
  const [runs, setRuns] = useState<RunRow[]>([]);
  const [showAll, setShowAll] = useState(false);
  const [findings, setFindings] = useState<Finding[]>([]);
  const [expStatus, setExpStatus] = useState<Exp | null>(null);
  const [busy, setBusy] = useState(false);
  const [runErr, setRunErr] = useState("");

  const go = useCallback((s: string, e?: string) => router.replace(`/dashboards?site=${encodeURIComponent(s)}${e ? `&exp=${encodeURIComponent(e)}` : ""}`), [router]);

  const loadDashes = useCallback(() => {
    api<Dash[]>("/dashboards").then(d => { setDashes(d); setErr(""); if (!site && d[0]) go(d[0].name); }).catch(e => setErr(String(e)));
  }, [site, go]);
  useEffect(() => {
    loadDashes();
    const t = setInterval(loadDashes, 6000);   // the "not running" notice clears by itself once the site is started
    return () => clearInterval(t);
  }, [loadDashes]);

  const loadRuns = useCallback(() => {
    if (!site) return;
    // By default only the most recent test is shown, so it is clear what just passed or failed; "all earlier runs" is a toggle.
    const scope = exp ? `&experiment_id=${encodeURIComponent(exp)}` : showAll ? "" : "&latest=true";
    api<RunRow[]>(`/runs?dashboard=${encodeURIComponent(site)}&limit=500${scope}`).then(setRuns).catch(() => undefined);
    if (exp) api<Exp>(`/experiments/${exp}`).then(setExpStatus).catch(() => undefined);
  }, [site, exp, showAll]);
  const active = runs.some(r => ["pending", "running"].includes(r.status)) || (!!exp && !["completed", "complete", "done"].includes(expStatus?.status ?? ""));
  useEffect(() => {
    setRuns([]); setExpStatus(null);
    loadRuns();
    const t = setInterval(loadRuns, 4000);
    return () => clearInterval(t);
  }, [loadRuns]);

  const finishedCount = runs.filter(r => ["completed", "failed"].includes(r.status)).length;
  useEffect(() => {
    if (!site || tab !== "report") return;
    api<Finding[]>(`/findings?dashboard=${encodeURIComponent(site)}`).then(setFindings).catch(() => undefined);
  }, [site, tab, finishedCount, showAll, exp]);

  const runAgain = async () => {
    setBusy(true); setRunErr("");
    try {
      const r = await post<{ experiment_id: string }>("/experiments/launch", {
        dashboards: [site], name: `again-${site}-${Date.now().toString(36)}`.replace(/[^A-Za-z0-9._-]/g, "-").slice(0, 60), repetitions: 1, pilot_limit: 30 });
      setTab("runs"); go(site, r.experiment_id);
    } catch (e) { setRunErr(String(e)); }
    finally { setBusy(false); }
  };

  const dash = dashes?.find(d => d.name === site);
  const done = runs.filter(r => r.status === "completed");
  const succeeded = done.filter(r => r.success && !r.abandoned);
  const abandoned = done.filter(r => r.abandoned);
  const cost = runs.reduce((s, r) => s + (r.total_cost ?? 0), 0);
  const counts = expStatus?.run_counts ?? {};
  const expDone = (counts.completed ?? 0) + (counts.failed ?? 0);
  const expTotal = Object.values(counts).reduce((a, b) => a + b, 0);

  const levels = ["low", "high", "custom"].map(l => {
    const rs = done.filter(r => r.literacy_level === l);
    return { level: l, n: rs.length, ok: rs.filter(r => r.success && !r.abandoned).length, gave: rs.filter(r => r.abandoned).length,
      steps: rs.length ? rs.reduce((s, r) => s + (r.total_steps ?? 0), 0) / rs.length : 0 };
  }).filter(x => x.n > 0);
  const shown = new Set(runs.map(r => r.run_id));
  const agentFindings = findings.filter(f => f.source === "agent" && f.run_id && shown.has(f.run_id));
  const siteUrl = dash?.base_url ?? "";

  return (
    <>
      <div className="eyebrow">Your Site</div>
      <h1>{dash?.label ?? (site || "Dashboard")}</h1>
      {err && <p role="alert">Could not reach the backend ({API}): {err}</p>}
      <div className="buttons" role="tablist" aria-label="Workspace">
        {dashes && dashes.length > 1 && (
          <select aria-label="Site" value={site} onChange={e => { setFindings([]); go(e.target.value); }} style={{ maxWidth: 240 }}>
            {dashes.map(d => <option key={d.name} value={d.name}>{d.up ? "● " : "○ "}{d.label}</option>)}
          </select>
        )}
        {([["live", "Live site"], ["runs", `Runs (${runs.length})`], ["report", "Report"]] as [Tab, string][]).map(([k, l]) => (
          <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)}>{l}</button>
        ))}
        <span style={{ marginLeft: "auto", display: "flex", gap: 8 }}>
          <button type="button" onClick={runAgain} disabled={busy || !site || !dash?.up} title={dash?.up ? "" : "Start the site first"}>{busy ? "Starting…" : "Run again"}</button>
          <a href="/setup" className="btn secondary">Change tasks</a>
        </span>
      </div>
      {runErr && <p role="alert">{runErr}</p>}
      {dash && !dash.up && (
        <div className="panel" role="alert" style={{ marginTop: 14, borderLeft: "4px solid var(--amber)" }}>
          <strong>{dash.label} is not running right now.</strong> Start it the way you normally do. Runs and the live view need it. This page checks again by itself.
          <div className="buttons" style={{ marginTop: 10 }}><button type="button" className="secondary" onClick={loadDashes}>Check again</button></div>
        </div>
      )}

      {exp && active && (
        <div className="panel" aria-live="polite" style={{ marginTop: 14 }}>
          <strong>Your test is running.</strong> {expDone}/{expTotal || "?"} runs finished · ${(expStatus?.cost_so_far ?? cost).toFixed(4)} so far. This page updates by itself.
          {expTotal > 0 && <progress value={expDone} max={expTotal} style={{ width: "100%", display: "block", marginTop: 8 }} />}
        </div>
      )}

      {tab === "live" && (
        <>
          <p className="hint">{dash?.roles.map(r => `${r.role}${r.has_login ? ` (${r.username})` : ""}`).join(" · ")}. If the frame is blank, the site does not allow embedding: use Open in new tab.</p>
          <div className="cinema-frame" style={{ marginTop: 12 }}>
            <div className="cinema-bar">
              <div className="cinema-dots" aria-hidden="true"><span /><span /><span /></div>
              <span className="mono" style={{ color: "var(--muted-on-dark)" }}>{siteUrl}</span>
              {siteUrl && <a href={siteUrl} target="_blank" rel="noreferrer" className="tag gold">Open in new tab ↗</a>}
            </div>
            {siteUrl && <iframe key={site} src={siteUrl} title={site} style={{ width: "100%", height: "72vh", border: "none", display: "block", background: "#fff" }} />}
          </div>
          <p className="hint">Built-in test sites and the API reference: <a href="http://localhost:3001" target="_blank" rel="noreferrer">Dashboard A</a> · <a href="http://localhost:5002" target="_blank" rel="noreferrer">Dashboard B</a> · <a href={`${API}/docs`} target="_blank" rel="noreferrer">API docs</a></p>
        </>
      )}

      {tab === "runs" && (
        <>
          <div className="kpi-grid" style={{ marginTop: 14 }}>
            <div className="kpi-card"><div className="kpi-label">Runs</div><div className="kpi-value">{runs.length}</div></div>
            <div className="kpi-card"><div className="kpi-label">Reached the goal</div><div className="kpi-value" style={{ color: "var(--emerald)" }}>{succeeded.length}</div></div>
            <div className="kpi-card"><div className="kpi-label">Gave up</div><div className="kpi-value">{abandoned.length}</div></div>
            <div className="kpi-card"><div className="kpi-label">Cost</div><div className="kpi-value" style={{ color: "var(--gold-700)" }}>${cost.toFixed(2)}</div></div>
          </div>
          <label className="inline" style={{ marginTop: 12 }}>
            <input type="checkbox" checked={showAll && !exp} disabled={!!exp} onChange={e => setShowAll(e.target.checked)} />
            {exp ? "Showing the test you just started. " : showAll ? "Showing every run ever made for this site. " : "Showing your most recent test only. "}
            {!exp && "Include earlier runs"}
          </label>
          {runs.length === 0 ? (
            <div className="panel"><p className="hint">No runs for this site yet. Press <strong>Run again</strong> or go through Setup.</p></div>
          ) : (
            <div className="table-wrap">
              <table>
                <thead><tr><th>Task</th><th>Role</th><th>User type</th><th>Result</th><th>Why</th><th>Steps</th><th>Cost</th></tr></thead>
                <tbody>
                  {runs.map(r => (
                    <tr key={r.run_id}>
                      <td className="mono">{r.task_id}</td>
                      <td>{r.role}</td>
                      <td><span className="tag gold">{r.condition}{r.literacy_level ? ` · ${r.literacy_level}` : ""}</span></td>
                      <td><span className={`status ${label(r)}`}>{label(r) === "success" ? "✓ passed" : label(r) === "failure" ? "✗ failed" : label(r) === "abandoned" ? "gave up" : label(r)}</span></td>
                      <td className="hint">{(r.termination_reason ?? "").replace(/_/g, " ") || "-"}</td>
                      <td>{r.total_steps ?? "-"}</td>
                      <td>${(r.total_cost ?? 0).toFixed(4)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}

      {tab === "report" && (
        <>
          <div className="panel" style={{ marginTop: 14 }}>
            <h2>What happened{exp ? " in your latest test" : showAll ? " across all runs" : " in your most recent test"}</h2>
            {done.length === 0 ? <p className="hint">No finished runs yet. The report fills in as runs complete.</p> : (
              <>
                <p>{done.length} test run{done.length === 1 ? "" : "s"} finished. <strong>{pct(succeeded.length, done.length)}</strong> reached the goal and {abandoned.length} gave up.</p>
                {levels.length > 0 && (
                  <div className="table-wrap">
                    <table>
                      <thead><tr><th>User type</th><th>Runs</th><th>Reached the goal</th><th>Gave up</th><th>Average steps</th></tr></thead>
                      <tbody>
                        {levels.map(l => (
                          <tr key={l.level}>
                            <td style={{ textTransform: "capitalize" }}>{l.level === "custom" ? "The person you described" : `${l.level} literacy and digital skill`}</td>
                            <td>{l.n}</td><td>{pct(l.ok, l.n)}</td><td>{l.gave}</td><td>{l.steps.toFixed(1)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
                <p className="hint">Small test batches are indicative only. Compare the two user types: a big gap means the screens work for experienced users but not for people who read less or use fewer icons.</p>
              </>
            )}
          </div>
          <div className="panel">
            <h2>Problems the testers ran into ({agentFindings.length})</h2>
            {agentFindings.length === 0 ? <p className="hint">Nothing reported yet.</p> : (
              <ul className="clean-list">
                {agentFindings.map(f => {
                  const ev = f.evidence && typeof f.evidence === "object" ? f.evidence : {};
                  return (
                    <li key={f.finding_id} style={{ marginBottom: 10 }}>
                      <span className="tag warn">{f.issue_type ?? "issue"}</span>{" "}
                      <strong>{f.role}</strong> on <span className="mono">{f.page ?? "?"}</span>: {String((ev as Record<string, unknown>).description ?? "").slice(0, 220) || "see the replay"}{" "}
                      <a href={`/review?finding=${f.finding_id}`}>Watch the replay →</a>
                    </li>
                  );
                })}
              </ul>
            )}
          </div>
        </>
      )}
    </>
  );
}

export default function Dashboards() {
  return <Suspense fallback={<p className="hint">Loading…</p>}><Workspace /></Suspense>;
}
