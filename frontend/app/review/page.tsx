"use client";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { API, api, post, screenshotUrl } from "@/lib/api";
import type { Finding, Recommendation, ReviewLabel, Run, TraceStep, Verdict } from "@/lib/types";
import { outcomeIcon, outcomeOf, runName, taskTitle, whoLabel, type TaskLite } from "@/lib/runNames";

type Filter = "all" | "failed" | "passed";

const VERDICTS: [Verdict, string][] = [["valid", "Valid"], ["false_positive", "False positive"], ["resolved", "Resolved"]];

// Shows the step screenshot, or says plainly when the image file is not on this machine (e.g. a cleaned-up fixture run).
function Shot({ src, alt }: { src: string; alt: string }) {
  const [failed, setFailed] = useState(false);
  if (failed) return <span>Screenshot file not available for this step. Pick a finding from a real run to see its screens.</span>;
  // eslint-disable-next-line @next/next/no-img-element
  return <img src={src} alt={alt} onError={() => setFailed(true)} />;
}

function ReviewInner() {
  const params = useSearchParams();
  const [findings, setFindings] = useState<Finding[] | null>(null);
  const [error, setError] = useState("");
  const [trace, setTrace] = useState<TraceStep[]>([]);
  const [fid, setFid] = useState(params.get("finding") ?? "");
  const [rid, setRid] = useState(params.get("run") ?? "");
  const [runs, setRuns] = useState<Run[]>([]);
  const [tasks, setTasks] = useState<Record<string, TaskLite>>({});
  const [filter, setFilter] = useState<Filter>("all");
  const [site, setSite] = useState(params.get("site") ?? "");
  const [siteNames, setSiteNames] = useState<Record<string, string>>({});
  const [step, setStep] = useState(0);
  const [reviewer, setReviewer] = useState("");
  const [note, setNote] = useState("");
  const [labels, setLabels] = useState<ReviewLabel[]>([]);
  const [saveError, setSaveError] = useState("");
  const [recs, setRecs] = useState<Record<string, Recommendation | string>>({});

  useEffect(() => {
    api<Finding[]>("/findings").then(setFindings).catch(e => setError(`Could not load findings from ${API}: ${e}`));
    api<Run[]>("/runs?limit=2000").then(setRuns).catch(() => {});
    api<{ name: string; label?: string }[]>("/dashboards").then(ds => setSiteNames(Object.fromEntries(ds.map(d => [d.name, d.label || d.name])))).catch(() => {});
    api<TaskLite[]>("/tasks").then(ts => setTasks(Object.fromEntries(ts.map(t => [t.task_id, t])))).catch(() => {});
  }, []);
  // Default to a real run: the synthetic SYN-* fixture runs have no screenshots on disk.
  // A review is about one run (one tester doing one task). Real runs first; the synthetic SYN-* fixtures have no screenshots.
  const siteName = (d: string) => siteNames[d] ?? d.replace(/_/g, " ").replace(/^./, c => c.toUpperCase());
  const allReal = runs.filter(r => !r.task_id.startsWith("SYN-") && r.status !== "pending");
  const sites = [...new Set(allReal.map(r => r.dashboard))];
  const real = allReal.filter(r => !site || r.dashboard === site);
  const shown = real.filter(r => filter === "all" || (filter === "passed" ? outcomeOf(r).key === "passed" : outcomeOf(r).key !== "passed"));
  const fromFinding = findings?.find(f => f.finding_id === fid)?.run_id ?? "";
  const run = runs.find(r => r.run_id === (rid || fromFinding)) ?? shown[0] ?? real[0];
  const runId = run?.run_id ?? null;
  const runFindings = (findings ?? []).filter(f => f.run_id === runId);
  const finding = runFindings.find(f => f.finding_id === fid) ?? runFindings[0];
  useEffect(() => {
    let stale = false;  // a slower reply for a previously selected finding must not overwrite this one
    setTrace([]);
    if (runId) api<TraceStep[]>(`/traces/${runId}`).then(t => { if (!stale) setTrace(t); }).catch(() => {});
    return () => { stale = true; };
  }, [runId]);

  if (error) return <><div className="eyebrow">Trace Theatre</div><h1>Review and replay</h1><p role="alert">{error}</p></>;
  if (!findings) return <><div className="eyebrow">Trace Theatre</div><h1>Review and replay</h1><div className="panel"><p className="hint">Loading findings…</p></div></>;
  if (!run) return <><div className="eyebrow">Trace Theatre</div><h1>Review and replay</h1><div className="panel"><p className="hint">No test runs to review yet. Run a test first.</p></div></>;
  const current = trace[Math.min(step, trace.length - 1)];
  const existing = finding ? labels.find(l => l.finding_id === finding.finding_id) : undefined;
  const outcome = outcomeOf(run);
  const bad = outcome.key !== "passed";

  const mark = async (verdict: Verdict) => {
    if (!finding) return;
    const label = { finding_id: finding.finding_id, reviewer: reviewer.trim(), verdict, note };
    try {
      await post<ReviewLabel>("/labels", label);
      setSaveError("");
      setLabels(ls => [...ls.filter(l => l.finding_id !== label.finding_id), label]);
    } catch (e) {
      setSaveError(`Label not saved: ${e}`);
    }
  };

  const recommend = (id: string) => {
    setRecs(r => ({ ...r, [id]: "Writing…" }));
    post<Recommendation>(`/findings/${encodeURIComponent(id)}/recommendation`, {})
      .then(rec => setRecs(r => ({ ...r, [id]: rec })))
      .catch(e => setRecs(r => ({ ...r, [id]: `Could not write a recommendation: ${e}` })));
  };
  const rec = finding ? recs[finding.finding_id] : undefined;

  return (
    <>
      <div className="eyebrow">Trace Theatre</div>
      <h1>Review and replay</h1>
      <div className="panel">
        <div className="buttons" role="group" aria-label="Show">
          {([["all", `All tests (${real.length})`], ["failed", `Problems (${real.filter(r => outcomeOf(r).key !== "passed").length})`], ["passed", `Passed (${real.filter(r => outcomeOf(r).key === "passed").length})`]] as [Filter, string][]).map(([k, t]) => (
            <button key={k} type="button" className={filter === k ? "" : "secondary"} aria-pressed={filter === k} onClick={() => { setFilter(k); setRid(""); setFid(""); setStep(0); }}>{t}</button>
          ))}
        </div>
        {sites.length > 1 && (
          <label>Website
            <select value={site} onChange={e => { setSite(e.target.value); setRid(""); setFid(""); setStep(0); }}>
              <option value="">All websites ({allReal.length} tests)</option>
              {sites.map(d => <option key={d} value={d}>{siteName(d)} ({allReal.filter(r => r.dashboard === d).length} tests)</option>)}
            </select>
          </label>
        )}
        <label>Which test do you want to look at?
          <select value={run.run_id} onChange={e => { setRid(e.target.value); setFid(""); setStep(0); setNote(""); }}>
            {(shown.some(r => r.run_id === run.run_id) ? shown : [run, ...shown]).map(r => <option key={r.run_id} value={r.run_id}>{site ? "" : `${siteName(r.dashboard)} · `}{runName(r, tasks)}</option>)}
          </select>
        </label>
        <div className="result" style={{ marginTop: 12 }} role="status">
          <b>{outcomeIcon(outcome)} {outcome.label}.</b>
          <span><span className="tag gold">{siteName(run.dashboard)}</span> {whoLabel(run)} tried to: <b>{taskTitle(run.task_id, tasks)}</b>.{" "}
            {outcome.key === "passed" ? "The goal was reached, so look at the screens to see how smooth it was."
              : outcome.key === "gaveup" ? "The tester ran out of patience before finishing. Look for the screen where it got stuck."
              : outcome.key === "failed" ? "The goal was not reached. Look for the step where it went wrong." : ""}
            {run.total_steps != null ? ` (${run.total_steps} steps)` : ""}</span>
        </div>
        {runFindings.length > 0 && (
          <label>Problems found in this test ({runFindings.length})
            <select value={finding?.finding_id} onChange={e => { setFid(e.target.value); setNote(""); }}>
              {runFindings.map(f => <option key={f.finding_id} value={f.finding_id}>{f.issue_type ?? "Issue"} on {f.page ?? "a page"}{f.element ? ` (${f.element})` : ""}</option>)}
            </select>
          </label>
        )}
      </div>

      <section className="panel">
        <h2>Replay {bad ? "of what went wrong" : "of the successful test"}</h2>
        {trace.length === 0 ? <p className="hint">No steps were recorded for this test.</p> : (
          <>
            <label>Step {current.step} of {trace[trace.length - 1].step}
              <input type="range" min={0} max={trace.length - 1} value={step} onChange={e => setStep(Number(e.target.value))} />
            </label>
            <div className="cinema-frame" style={{ marginTop: 14 }}>
              <div className="cinema-bar">
                <div className="cinema-dots" aria-hidden="true"><span /><span /><span /></div>
                <span className="mono" style={{ color: "var(--muted-on-dark)" }}>Step {current.step} · {current.action}</span>
                <span className="tag gold">{run.role}</span>
              </div>
              <div className="shot" style={{ margin: 0, border: "none", borderRadius: 0 }}>
                {current.screenshot_path && runId
                  ? <Shot key={`${runId}-${current.step}`} src={screenshotUrl(runId, current.step)} alt={`Screen at step ${current.step}, target outlined`} />
                  : <span>Screenshot (target outlined) appears here</span>}
              </div>
            </div>
            <dl className="steps">
              <dt>Action</dt><dd>{current.action}{current.target_id ? ` → ${current.target_id}` : ""}</dd>
              <dt>Agent reasoning</dt><dd>{current.reasoning}</dd>
              {current.reported_issue && <><dt>Reported problem</dt><dd style={{ color: "var(--rose)" }}>{current.reported_issue}</dd></>}
            </dl>
          </>
        )}
      </section>

      {!finding && <section className="panel"><p className="hint">{bad ? "No specific problem was recorded for this test, but it did not reach its goal. The replay above shows why." : "No problems were reported in this test."}</p></section>}
      {finding && <><div className="cols">
        <section className="panel">
          <h2>Evidence</h2>
          <pre>{JSON.stringify(finding.evidence, null, 1)}</pre>
        </section>

        <section className="panel">
          <h2>Recommendation</h2>
          {typeof rec === "object"
            ? <div className="card"><p><b>Change:</b> {rec.change}</p><p style={{ marginBottom: 0 }}><b>Why:</b> {rec.rationale}</p></div>
            : rec && <p role="status">{rec}</p>}
          <button type="button" className="secondary" onClick={() => recommend(finding.finding_id)} disabled={rec === "Writing…"}>
            {rec ? "Write again" : "Write a recommendation"}</button>
          <p className="hint">Asks the recommendation writer (an LLM call) for one interface-level change.</p>
        </section>
      </div>

      <section className="panel">
        <h2>Your verdict</h2>
        <div className="cols">
          <label>Reviewer <input value={reviewer} onChange={e => setReviewer(e.target.value)} placeholder="Your name" /></label>
          <label>Note <input value={note} onChange={e => setNote(e.target.value)} placeholder="Optional context" /></label>
        </div>
        <div className="buttons">
          {VERDICTS.map(([v, text]) => (
            <button key={v} type="button" disabled={!reviewer.trim()} aria-pressed={existing?.verdict === v} onClick={() => mark(v)}>{text}</button>
          ))}
        </div>
        {!reviewer.trim() && <p className="hint">Enter your name to label findings.</p>}
        {saveError && <p role="alert">{saveError}</p>}
        <p role="status">{labels.length} label(s) saved this session.</p>
      </section></>}
    </>
  );
}

export default function Review() {
  return <Suspense><ReviewInner /></Suspense>;
}
