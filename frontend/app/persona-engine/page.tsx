"use client";
import { useState } from "react";
import { TiltCard } from "@/components/TiltCard";
import { post } from "@/lib/api";

// Shows what the Persona Engine lets an agent SEE at low / medium / high for any HTML (POST /personas/engine-preview).
type El = { id: string; role: string; visible_text: string; masked: boolean };
type Obs = { text_blocks: string[]; elements: El[]; budget_left: number };
type Preview = Record<string, { observation: Obs }>;

const SAMPLE = `<h1>Patient Portal Overview</h1>
<p>Your anticoagulant dosage requires periodic titration and monitoring of hypertension, and the clinic will review your prognosis and contraindication list during every scheduled consultation so that all treatment decisions remain consistent with the informed consent you provided earlier this year.</p>
<label for="n">Full name</label><input id="n" placeholder="Your name">
<button>Save details</button>
<button aria-label="Open settings panel" title="Settings"><svg width="14" height="14"><circle cx="7" cy="7" r="6"/></svg></button>
<div role="alert" class="error">Request failed: ERR_CONNECTION_RESET (HTTP 502). Please check your connection and try again.</div>`;

export default function PersonaEngine() {
  const [html, setHtml] = useState(SAMPLE);
  const [out, setOut] = useState<Preview | null>(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  async function run() {
    setBusy(true); setErr("");
    try { setOut(await post<Preview>("/personas/engine-preview", { html, levels: ["low", "medium", "high"] })); }
    catch (e) { setOut(null); setErr(String(e)); }
    finally { setBusy(false); }
  }

  return (
    <>
      <div className="eyebrow">Perception Simulator</div>
      <h1>Persona Engine</h1>
      <p className="hint">The same page as seen by an agent at each level. Parameters are experimental starting values, not facts about real people.</p>
      <div className="panel">
        <label>Page HTML
          <textarea
            value={html}
            onChange={e => setHtml(e.target.value)}
            rows={9}
            style={{ font: "13px var(--font-mono), ui-monospace, monospace", lineHeight: 1.55 }}
          />
        </label>
        <div className="buttons">
          <button onClick={run} disabled={busy}>
            {busy ? "Simulating perception…" : "Show low / medium / high"}
          </button>
        </div>
        {err && <p role="alert">Could not reach the backend: {err}</p>}
      </div>
      {out && (
        <div className="cols">
          {["low", "medium", "high"].map(lv => (
            <TiltCard key={lv} className="panel" intensity={3}>
              <section aria-label={`${lv} level`}>
                <div className="tags" style={{ justifyContent: "space-between" }}>
                  <h2 style={{ margin: 0, textTransform: "capitalize" }}>{lv} literacy</h2>
                  <span className="tag gold">Budget {out[lv].observation.budget_left}</span>
                </div>
                <h3 style={{ marginTop: 14 }}>Text the agent reads</h3>
                {out[lv].observation.text_blocks.map((t, i) => <p key={i} className="card">{t}</p>)}
                <h3 style={{ marginTop: 14 }}>Controls it can use</h3>
                <ul className="clean-list">
                  {out[lv].observation.elements.map(e => (
                    <li key={e.id}>
                      <span className="mono" style={{ color: "var(--gold-700)", fontWeight: 600 }}>{e.id}</span>{" "}
                      <span>{e.role}: {e.visible_text}</span>
                      {e.masked && <span className="tag warn" style={{ marginLeft: 8 }}>masked</span>}
                    </li>
                  ))}
                </ul>
              </section>
            </TiltCard>
          ))}
        </div>
      )}
    </>
  );
}
