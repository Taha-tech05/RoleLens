"use client";
// shortcut: state lives in the page until Taha's task API (T3) and the persona-spec builder (T5) exist.
import { useState } from "react";
import type { Level, PersonaSpec, Task } from "@/lib/types";

type RoleForm = { role: string; username: string; password: string; literacy: Level; digital_skill: Level; constraints: string };
const LEVELS: Level[] = ["low", "medium", "high"];
const emptyRole = (role: string): RoleForm => ({ role, username: "", password: "", literacy: "medium", digital_skill: "medium", constraints: "" });

export default function Setup() {
  const [url, setUrl] = useState("");
  const [roles, setRoles] = useState<RoleForm[]>([emptyRole("student"), emptyRole("teacher")]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [specs, setSpecs] = useState<PersonaSpec[] | null>(null);

  const setRole = (i: number, patch: Partial<RoleForm>) => setRoles(rs => rs.map((r, j) => (j === i ? { ...r, ...patch } : r)));
  const setTask = (i: number, patch: Partial<Task>) => setTasks(ts => ts.map((t, j) => (j === i ? { ...t, ...patch } : t)));
  const addTask = () => setTasks(ts => [...ts, { task_id: `T${ts.length + 1}`, dashboard: url, role: roles[0].role, description: "",
    expected_outcome: { type: "text", value: "" }, max_steps: 35 }]);

  // Placeholder for the LLM persona-spec builder: shows the fields the owner will confirm.
  const draftSpecs = () => setSpecs(roles.map(r => ({ role: r.role, literacy: r.literacy, digital_skill: r.digital_skill,
    constraints: r.constraints.split(",").map(s => s.trim()).filter(Boolean),
    narrative: `A ${r.role} with ${r.literacy} literacy and ${r.digital_skill} digital skill.`, confirmed_by_owner: false })));

  const tasksValid = tasks.length > 0 && tasks.every(t => t.description.trim() && t.expected_outcome.value.trim());

  return (
    <>
      <h1>Setup</h1>
      <section className="panel">
        <h2>Site</h2>
        <label>Dashboard URL <input type="url" value={url} onChange={e => setUrl(e.target.value)} placeholder="https://staging.example.com" required /></label>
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
            <label>Role <select value={t.role} onChange={e => setTask(i, { role: e.target.value })}>{roles.map(r => <option key={r.role}>{r.role}</option>)}</select></label>
            <label className="grow">Task in plain English <input value={t.description} onChange={e => setTask(i, { description: e.target.value })} placeholder="Submit your answer for Functions Quiz" /></label>
            <label>Outcome type <select value={t.expected_outcome.type} onChange={e => setTask(i, { expected_outcome: { ...t.expected_outcome, type: e.target.value as "url" | "text" | "db" } })}>
              <option value="url">URL</option><option value="text">Text on page</option><option value="db">Database row</option></select></label>
            <label className="grow">Expected outcome <input value={t.expected_outcome.value} onChange={e => setTask(i, { expected_outcome: { ...t.expected_outcome, value: e.target.value } })} placeholder="was submitted" /></label>
            <label>Max steps <input type="number" min={5} max={60} value={t.max_steps} onChange={e => setTask(i, { max_steps: Number(e.target.value) })} /></label>
            <button type="button" className="secondary" onClick={() => setTasks(ts => ts.filter((_, j) => j !== i))}>Remove</button>
          </fieldset>
        ))}
        <button type="button" onClick={addTask}>Add task</button>
      </section>

      <section className="panel">
        <h2>Persona spec</h2>
        <button type="button" onClick={draftSpecs} disabled={!url || !tasksValid}>Draft persona spec</button>
        {!tasksValid && <p className="hint">Add at least one task, each with an expected outcome, first.</p>}
        {specs && (
          <>
            <div className="cols">
              {specs.map((s, i) => (
                <article key={s.role} className="card">
                  <h3>{s.role}</h3>
                  <p>Literacy <b>{s.literacy}</b> · Digital skill <b>{s.digital_skill}</b></p>
                  <p>{s.constraints.join(", ") || "No extra constraints"}</p>
                  <p>{s.narrative}</p>
                  <label className="inline"><input type="checkbox" checked={s.confirmed_by_owner}
                    onChange={e => setSpecs(ss => ss!.map((x, j) => (j === i ? { ...x, confirmed_by_owner: e.target.checked } : x)))} />
                    This persona is correct</label>
                </article>
              ))}
            </div>
            <button type="button" disabled={!specs.every(s => s.confirmed_by_owner)}>Start runs</button>
          </>
        )}
      </section>
    </>
  );
}
