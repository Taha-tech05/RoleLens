"use client";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { API, api, post, screenshotUrl } from "@/lib/api";
import type { Finding, Recommendation, ReviewLabel, TraceStep, Verdict } from "@/lib/types";

const VERDICTS: [Verdict, string][] = [["valid", "Valid"], ["false_positive", "False positive"], ["resolved", "Resolved"]];

function ReviewInner() {
  const params = useSearchParams();
  const [findings, setFindings] = useState<Finding[] | null>(null);
  const [error, setError] = useState("");
  const [trace, setTrace] = useState<TraceStep[]>([]);
  const [fid, setFid] = useState(params.get("finding") ?? "");
  const [step, setStep] = useState(0);
  const [reviewer, setReviewer] = useState("");
  const [note, setNote] = useState("");
  const [labels, setLabels] = useState<ReviewLabel[]>([]);
  const [saveError, setSaveError] = useState("");
  const [recs, setRecs] = useState<Record<string, Recommendation | string>>({});

  useEffect(() => {
    api<Finding[]>("/findings").then(setFindings).catch(e => setError(`Could not load findings from ${API}: ${e}`));
  }, []);
  const finding = findings?.find(f => f.finding_id === fid) ?? findings?.[0];
  // Page scans (axe, detector) have no steps of their own, even when they carry a run_id.
  const runId = finding && (finding.source === "agent" || finding.source === "ux_agent") ? finding.run_id : null;
  useEffect(() => {
    let stale = false;  // a slower reply for a previously selected finding must not overwrite this one
    setTrace([]);
    if (runId) api<TraceStep[]>(`/traces/${runId}`).then(t => { if (!stale) setTrace(t); }).catch(() => {});
    return () => { stale = true; };
  }, [runId]);

  if (error) return <><h1>Review and replay</h1><p role="alert">{error}</p></>;
  if (!findings) return <><h1>Review and replay</h1><p>Loading findings…</p></>;
  if (!finding) return <><h1>Review and replay</h1><p>No findings to review yet.</p></>;
  const current = trace[Math.min(step, trace.length - 1)];
  const existing = labels.find(l => l.finding_id === finding.finding_id);

  const mark = async (verdict: Verdict) => {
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
  const rec = recs[finding.finding_id];

  return (
    <>
      <h1>Review and replay</h1>
      <label>Finding <select value={finding.finding_id} onChange={e => { setFid(e.target.value); setStep(0); setNote(""); }}>
        {findings.map(f => <option key={f.finding_id} value={f.finding_id}>{f.finding_id}: {f.issue_type ?? "issue"} ({f.page})</option>)}
      </select></label>

      <section className="panel">
        <h2>Replay</h2>
        {trace.length === 0 ? <p>This finding comes from a page scan, not an agent run, so there are no steps to replay.</p> : (
          <>
            <label>Step {current.step} of {trace[trace.length - 1].step}
              <input type="range" min={0} max={trace.length - 1} value={step} onChange={e => setStep(Number(e.target.value))} /></label>
            <div className="shot">
              {current.screenshot_path && runId
                ? <img src={screenshotUrl(runId, current.step)} alt={`Screen at step ${current.step}, target outlined`} />
                : <span>Screenshot (target outlined) appears here</span>}
            </div>
            <dl className="steps">
              <dt>Action</dt><dd>{current.action}{current.target_id ? ` → ${current.target_id}` : ""}</dd>
              <dt>Agent reasoning</dt><dd>{current.reasoning}</dd>
              {current.reported_issue && <><dt>Reported problem</dt><dd>{current.reported_issue}</dd></>}
            </dl>
          </>
        )}
      </section>

      <section className="panel">
        <h2>Evidence</h2>
        <pre>{JSON.stringify(finding.evidence, null, 1)}</pre>
      </section>

      <section className="panel">
        <h2>Recommendation</h2>
        {typeof rec === "object"
          ? <><p><b>Change:</b> {rec.change}</p><p><b>Why:</b> {rec.rationale}</p></>
          : rec && <p role="status">{rec}</p>}
        <button type="button" className="secondary" onClick={() => recommend(finding.finding_id)} disabled={rec === "Writing…"}>
          {rec ? "Write again" : "Write a recommendation"}</button>
        <p className="hint">Asks the recommendation writer (an LLM call) for one interface-level change.</p>
      </section>

      <section className="panel">
        <h2>Your verdict</h2>
        <label>Reviewer <input value={reviewer} onChange={e => setReviewer(e.target.value)} /></label>
        <label>Note <input value={note} onChange={e => setNote(e.target.value)} /></label>
        <div className="buttons">
          {VERDICTS.map(([v, text]) => (
            <button key={v} type="button" disabled={!reviewer.trim()} aria-pressed={existing?.verdict === v} onClick={() => mark(v)}>{text}</button>
          ))}
        </div>
        {!reviewer.trim() && <p className="hint">Enter your name to label findings.</p>}
        {saveError && <p role="alert">{saveError}</p>}
        <p role="status">{labels.length} label(s) saved this session.</p>
      </section>
    </>
  );
}

export default function Review() {
  return <Suspense><ReviewInner /></Suspense>;
}
