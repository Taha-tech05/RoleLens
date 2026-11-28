"use client";
// shortcut: persona drafts are a local placeholder; switch to POST /persona-specs/draft (T5) when its owner form is final.
import { useState } from "react";
import { TiltCard } from "@/components/TiltCard";
import { post } from "@/lib/api";
import type { Level, PersonaSpec, Task } from "@/lib/types";

type RoleForm = { role: string; username: string; password: string; literacy: Level; digital_skill: Level; constraints: string };
const LEVELS: Level[] = ["low", "medium", "high"];
const emptyRole = (role: string): RoleForm => ({ role, username: "", password: "", literacy: "medium", digital_skill: "medium", constraints: "" });

export default function Setup() {
  const [dashboard, setDashboard] = useState("");
  const [saved, setSaved] = useState("");
  const [roles, setRoles] = useState<RoleForm[]>([emptyRole("student"), emptyRole("teacher")]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [specs, setSpecs] = useState<PersonaSpec[] | null>(null);

  const setRole = (i: number, patch: Partial<RoleForm>) => {
    const old = roles[i].role, renamed = patch.role;
    if (renamed !== undefined) setTasks(ts => ts.map(t => (t.role === old ? { ...t, role: renamed } : t)));
    setRoles(rs => rs.map((r, j) => (j === i ? { ...r, ...patch } : r)));
  };
  const setTask = (i: number, patch: Partial<Task>) => setTasks(ts => ts.map((t, j) => (j === i ? { ...t, ...patch } : t)));
  const addTask = () => setTasks(ts => [...ts, { task_id: `T${Math.max(0, ...ts.map(t => Number(t.task_id.slice(1)))) + 1}`, dashboard, role: roles[0].role, description: "",
    expected_outcome: { type: "text", value: "" }, max_steps: 35 }]);

  // Placeholder for the LLM persona-spec builder: shows the fields the owner will confirm.
  const draftSpecs = () => setSpecs(roles.map(r => ({ role: r.role, literacy: r.literacy, digital_skill: r.digital_skill,
    constraints: r.constraints.split(",").map(s => s.trim()).filter(Boolean),
    narrative: `A ${r.role} with ${r.literacy} literacy and ${r.digital_skill} digital skill.`, confirmed_by_owner: false })));

  const save = async () => {
    try {
      for (const t of tasks) await post("/tasks", t);
      for (const s of specs ?? []) await post("/personas", { ...s, dashboard });
      setSaved(`Saved ${tasks.length} task(s) and ${specs?.length ?? 0} persona(s).`);
    } catch (e) {
      setSaved(`Not saved: ${e}`);
    }
  };

  const tasksValid = tasks.length > 0 && tasks.every(t => t.description.trim() && t.expected_outcome.value.trim() && t.max_steps >= 5 && t.max_steps <= 35);
  const rolesValid = roles.every(r => r.role.trim()) && new Set(roles.map(r => r.role.trim())).size === roles.length;

  return (
    <>
      <div className="eyebrow">Mission Configuration</div>
      <h1>Setup</h1>
      <section className="panel">
        <h2>Site</h2>
        <label>Dashboard name <input value={dashboard} onChange={e => { setDashboard(e.target.value); setTasks(ts => ts.map(t => ({ ...t, dashboard: e.target.value }))); }} placeholder="dashboard_b" required /></label>
        <p className="hint">The name the dashboard is registered under in <code>backend/config/dashboards.json</code>.</p>
        <p className="hint">Only owned or staging sites, with test accounts and synthetic data.</p>
      </section>

      <section className="panel">
        <h2>Roles</h2>
        <div className="cols">
          {roles.map((r, i) => (
            <fieldset key={i}>
              <legend>Role {i + 1}</legend>
              <label>Name <input value={r.role} onChange={e => setRole(i, { role: e.target.value })} /></label>
              <label>Test account username <input value={r.username} onChange={e => setRole(i, { username: e.target.value })} autoComplete="off" /></label>
              <label>Test account password <input type="password" value={r.password} onChange={e => setRole(i, { password: e.target.value })} autoComplete="new-password" /></label>
              <label>Literacy <select value={r.literacy} onChange={e => setRole(i, { literacy: e.target.value as Level })}>{LEVELS.map(l => <option key={l}>{l}</option>)}</select></label>
              <label>Digital skill <select value={r.digital_skill} onChange={e => setRole(i, { digital_skill: e.target.value as Level })}>{LEVELS.map(l => <option key={l}>{l}</option>)}</select></label>
              <label>Constraints (comma separated) <input value={r.constraints} onChange={e => setRole(i, { constraints: e.target.value })} placeholder="mobile use, weak eyesight" /></label>
            </fieldset>
          ))}
        </div>
      </section>

      <section className="panel">
        <h2>Tasks and expected outcomes</h2>
        {tasks.map((t, i) => (
          <fieldset key={t.task_id} className="row">
            <legend>{t.task_id}</legend>
            <label>Role <select value={t.role} onChange={e => setTask(i, { role: e.target.value })}>{roles.map((r, j) => <option key={j}>{r.role}</option>)}</select></label>
            <label className="grow">Task in plain English <input value={t.description} onChange={e => setTask(i, { description: e.target.value })} placeholder="Submit your answer for Functions Quiz" /></label>
            <label>Outcome type <select value={t.expected_outcome.type} onChange={e => setTask(i, { expected_outcome: { ...t.expected_outcome, type: e.target.value as "url" | "text" | "db" } })}>
              <option value="url">URL</option><option value="text">Text on page</option><option value="db">Database row</option></select></label>
            <label className="grow">Expected outcome <input value={t.expected_outcome.value} onChange={e => setTask(i, { expected_outcome: { ...t.expected_outcome, value: e.target.value } })} placeholder="was submitted" /></label>
            <label>Max steps <input type="number" min={5} max={35} value={t.max_steps} onChange={e => setTask(i, { max_steps: Number(e.target.value) })} /></label>
            <button type="button" className="secondary" aria-label={`Remove task ${t.task_id}`} onClick={() => setTasks(ts => ts.filter((_, j) => j !== i))}>Remove</button>
          </fieldset>
        ))}
        <button type="button" onClick={addTask}>+ Add task</button>
      </section>

      <section className="panel">
        <h2>Persona spec</h2>
        <button type="button" onClick={draftSpecs} disabled={!dashboard.trim() || !tasksValid || !rolesValid}>Draft persona spec</button>
        {!tasksValid && <p className="hint">Add at least one task, each with an expected outcome and at least 5 steps, first.</p>}
        {!rolesValid && <p className="hint">Each role needs a unique name.</p>}
        {specs && (
          <>
            <div className="cols" style={{ marginTop: 14 }}>
              {specs.map((s, i) => (
                <TiltCard key={i} className="card" intensity={5}>
                  <article>
                    <h3>{s.role}</h3>
                    <div className="tags">
                      <span className="tag">Literacy: {s.literacy}</span>
                      <span className="tag">Digital: {s.digital_skill}</span>
                    </div>
                    <p className="hint">{s.constraints.join(", ") || "No extra constraints"}</p>
                    <p>{s.narrative}</p>
                    <label className="inline">
                      <input
                        type="checkbox"
                        checked={s.confirmed_by_owner}
                        onChange={e => setSpecs(ss => ss!.map((x, j) => (j === i ? { ...x, confirmed_by_owner: e.target.checked } : x)))}
                      />
                      This persona is correct
                    </label>
                  </article>
                </TiltCard>
              ))}
            </div>
            <div className="buttons">
              <button type="button" onClick={save} disabled={!specs.every(s => s.confirmed_by_owner)}>Save tasks and personas</button>
            </div>
            {saved && <p role="status">{saved}</p>}
            <p className="hint">Saved tasks and personas are used by the experiment runner (<code>scripts/run_experiment.py</code>).</p>
          </>
        )}
      </section>
    </>
  );
}
