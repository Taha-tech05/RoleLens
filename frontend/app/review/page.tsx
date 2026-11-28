"use client";
// shortcut: labels are kept in page state and exported as JSON; POST them to the backend once it exists.
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { API, api, screenshotUrl } from "@/lib/api";
import type { Finding, ReviewLabel, TraceStep, Verdict } from "@/lib/types";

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

  useEffect(() => {
    api<Finding[]>("/findings").then(setFindings).catch(e => setError(`Could not load findings from ${API}: ${e}`));
  }, []);
  const finding = findings?.find(f => f.finding_id === fid) ?? findings?.[0];
  // Page scans (axe, detector) have no steps of their own, even when they carry a run_id.
  const runId = finding && (finding.source === "agent" || finding.source === "ux_agent") ? finding.run_id : null;
  useEffect(() => {
    setTrace([]);
    if (runId) api<TraceStep[]>(`/traces/${runId}`).then(setTrace).catch(() => setTrace([]));
  }, [runId]);

  if (error) return <><h1>Review and replay</h1><p role="alert">{error}</p></>;
  if (!findings) return <><h1>Review and replay</h1><p>Loading findings…</p></>;
  if (!finding) return <><h1>Review and replay</h1><p>No findings to review yet.</p></>;
  const current = trace[Math.min(step, trace.length - 1)];
  const existing = labels.find(l => l.finding_id === finding.finding_id);

  const mark = (verdict: Verdict) =>
    setLabels(ls => [...ls.filter(l => l.finding_id !== finding.finding_id), { finding_id: finding.finding_id, reviewer, verdict, note }]);

  const download = () => {
    const blob = new Blob([JSON.stringify(labels, null, 1)], { type: "application/json" });
    const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(blob), download: "review_labels.json" });
    a.click();
    URL.revokeObjectURL(a.href);
  };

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
        <h2>Your verdict</h2>
        <label>Reviewer <input value={reviewer} onChange={e => setReviewer(e.target.value)} /></label>
        <label>Note <input value={note} onChange={e => setNote(e.target.value)} /></label>
        <div className="buttons">
          {VERDICTS.map(([v, text]) => (
            <button key={v} type="button" disabled={!reviewer.trim()} aria-pressed={existing?.verdict === v} onClick={() => mark(v)}>{text}</button>
          ))}
        </div>
        {!reviewer.trim() && <p className="hint">Enter your name to label findings.</p>}
        <p>{labels.length} label(s) this session. <button type="button" className="secondary" onClick={download} disabled={!labels.length}>Download labels</button></p>
      </section>
    </>
  );
}

export default function Review() {
  return <Suspense><ReviewInner /></Suspense>;
}
