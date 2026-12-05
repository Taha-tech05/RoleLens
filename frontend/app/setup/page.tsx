"use client";
// Setup: pick (or register) a dashboard, load its roles, build tasks from templates, dry-run each expected outcome,
// confirm personas, save, and go straight to the run launcher.
// shortcut: persona drafts are a local template placeholder; switch to POST /persona-specs/draft (T5) when its owner form is final.
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { TiltCard } from "@/components/TiltCard";
import { api, post } from "@/lib/api";
import type { Level, PersonaSpec, Task } from "@/lib/types";

type DashRole = { role: string; has_login: boolean; username: string; start_path: string };
type Dash = { name: string; base_url: string; up: boolean; can_reset: boolean; verification_queries: string[]; roles: DashRole[] };
type RoleForm = { role: string; literacy: Level; digital_skill: Level; constraints: string; has_login: boolean; username: string };
type OutcomeType = "url" | "text" | "db" | "judge";
// value is plain text for url/text, JSON text for db ({"query_id": ..., "params": {...}}) and the criteria for judge.
type TaskDraft = { task_id: string; role: string; description: string; type: OutcomeType; value: string; max_steps: number };
type Probe = { ok: boolean; status: string; message: string; start_url?: string };
type NewRole = { role: string; username: string; password: string; login_url: string; start_path: string };

const LEVELS: Level[] = ["low", "medium", "high"];
const NEW = "__new__";
const emptyNewRole = (role = ""): NewRole => ({ role, username: "", password: "", login_url: "/login", start_path: "/" });

const roleForm = (r: DashRole): RoleForm => ({ role: r.role, literacy: "medium", digital_skill: "medium", constraints: "", has_login: r.has_login, username: r.username });

function toTask(d: TaskDraft, dashboard: string): Task {
  let value: unknown = d.value;
  if (d.type === "db") value = JSON.parse(d.value);
  if (d.type === "judge") value = { criteria: d.value };
  return { task_id: d.task_id, dashboard, role: d.role, description: d.description, max_steps: d.max_steps,
    expected_outcome: { type: d.type, value } as unknown as Task["expected_outcome"] };
}

function fromTask(t: Task, task_id: string): TaskDraft {
  const v: unknown = t.expected_outcome.value;
  const type = t.expected_outcome.type;
  let value = typeof v === "string" ? v : JSON.stringify(v);
  if (type === "judge" && v && typeof v === "object" && "criteria" in v) value = String((v as { criteria: unknown }).criteria);
  if (type === "url" && v && typeof v === "object" && "url" in v) value = String((v as { url: unknown }).url);
  if (type === "text" && v && typeof v === "object" && "text" in v) value = String((v as { text: unknown }).text);
  return { task_id, role: t.role, description: t.description, type, value, max_steps: t.max_steps };
}

export default function Setup() {
  const router = useRouter();
  const [dashes, setDashes] = useState<Dash[] | null>(null);
  const [loadErr, setLoadErr] = useState("");
  const [existing, setExisting] = useState<Task[]>([]);
  const [selected, setSelected] = useState("");
  const [roles, setRoles] = useState<RoleForm[]>([]);
  const [tasks, setTasks] = useState<TaskDraft[]>([]);
  const [probes, setProbes] = useState<Record<string, Probe | "running">>({});
  const [specs, setSpecs] = useState<PersonaSpec[] | null>(null);
  const [saved, setSaved] = useState("");
  const [didSave, setDidSave] = useState(false);

  // register-new form
  const [nName, setNName] = useState("");
  const [nUrl, setNUrl] = useState("http://localhost:");
  const [nReset, setNReset] = useState("");
  const [nRoles, setNRoles] = useState<NewRole[]>([emptyNewRole("user"), emptyNewRole("admin")]);
  const [regMsg, setRegMsg] = useState("");

  const reload = useCallback(async (pick?: string) => {
    try {
      const [d, t] = await Promise.all([api<Dash[]>("/dashboards"), api<Task[]>("/tasks")]);
      setDashes(d); setExisting(t); setLoadErr("");
      setSelected(cur => pick ?? (cur || d[0]?.name || ""));
    } catch (e) { setLoadErr(String(e)); }
  }, []);
  useEffect(() => { reload(); }, [reload]);

  const dash = dashes?.find(d => d.name === selected);

  // Choosing a dashboard loads its roles and clears everything that belonged to the previous one.
  useEffect(() => {
    setRoles(dash ? dash.roles.map(roleForm) : []);
    setTasks([]); setProbes({}); setSpecs(null); setSaved(""); setDidSave(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selected, dashes?.length]);

  const templates = existing.filter(t => t.dashboard === selected);
  const nextId = (extra: TaskDraft[]) => {
    const used = new Set([...existing.map(t => t.task_id), ...extra.map(t => t.task_id)]);
    let n = 1;
    while (used.has(`${selected}-${n}`)) n++;
    return `${selected}-${n}`;
  };
  const addTask = (tpl?: Task) => setTasks(ts => [...ts, tpl ? fromTask(tpl, nextId(ts)) :
    { task_id: nextId(ts), role: roles[0]?.role ?? "", description: "", type: "text", value: "", max_steps: 35 }]);
  const setTask = (i: number, patch: Partial<TaskDraft>) => {
    setTasks(ts => ts.map((t, j) => (j === i ? { ...t, ...patch } : t)));
    setProbes(p => { const q = { ...p }; delete q[tasks[i].task_id]; return q; });   // an edited outcome needs a new test
  };
  const setRole = (i: number, patch: Partial<RoleForm>) => {
    const old = roles[i].role;
    if (patch.role !== undefined) setTasks(ts => ts.map(t => (t.role === old ? { ...t, role: patch.role! } : t)));
    setRoles(rs => rs.map((r, j) => (j === i ? { ...r, ...patch } : r)));
  };

  const jsonError = (t: TaskDraft) => {
    if (t.type !== "db") return "";
    try {
      const v = JSON.parse(t.value);
      return v && typeof v === "object" && v.query_id ? "" : 'needs a "query_id"';
    } catch { return "not valid JSON"; }
  };

  const testOutcome = async (t: TaskDraft) => {
    setProbes(p => ({ ...p, [t.task_id]: "running" }));
    try {
      const task = toTask(t, selected);
      const r = await post<Probe>(`/dashboards/${selected}/check-outcome`, { role: t.role, expected_outcome: task.expected_outcome, description: t.description });
      setProbes(p => ({ ...p, [t.task_id]: r }));
    } catch (e) {
      setProbes(p => ({ ...p, [t.task_id]: { ok: false, status: "error", message: String(e) } }));
    }
  };

  const draftSpecs = () => setSpecs(roles.map(r => ({ role: r.role, literacy: r.literacy, digital_skill: r.digital_skill,
    constraints: r.constraints.split(",").map(s => s.trim()).filter(Boolean),
    narrative: `A ${r.role} with ${r.literacy} literacy and ${r.digital_skill} digital skill.`, confirmed_by_owner: false })));

  const save = async (thenRun: boolean) => {
    try {
      for (const t of tasks) await post("/tasks", toTask(t, selected));
      for (const s of specs ?? []) await post("/personas", { ...s, dashboard: selected });
      setSaved(`Saved ${tasks.length} task(s) and ${specs?.length ?? 0} persona(s).`);
      setDidSave(true);
      if (thenRun) router.push("/runs");
    } catch (e) {
      setSaved(`Not saved: ${e}`);
    }
  };

  const register = async () => {
    setRegMsg("");
    try {
      await post("/dashboards", { name: nName.trim(), base_url: nUrl.trim(), reset_url: nReset.trim() || null,
        roles: nRoles.filter(r => r.role.trim()).map(r => ({ ...r, role: r.role.trim(), username_field: "username", password_field: "password" })) });
      await reload(nName.trim());
    } catch (e) { setRegMsg(String(e)); }
  };
  const setNRole = (i: number, patch: Partial<NewRole>) => setNRoles(rs => rs.map((r, j) => (j === i ? { ...r, ...patch } : r)));

  const tasksValid = tasks.length > 0 && tasks.every(t => t.description.trim() && t.value.trim() && !jsonError(t) && t.role && t.max_steps >= 5 && t.max_steps <= 35);
  const rolesValid = roles.length > 0 && roles.every(r => r.role.trim()) && new Set(roles.map(r => r.role.trim())).size === roles.length;
  const regValid = /^[a-z][a-z0-9_]{1,40}$/.test(nName.trim()) && /^https?:\/\/.+/.test(nUrl.trim()) && nRoles.some(r => r.role.trim());
  const registering = selected === NEW;

  return (
    <>
      <div className="eyebrow">Mission Configuration</div>
      <h1>Setup</h1>

      <section className="panel">
        <h2>Dashboard</h2>
        {loadErr && <p role="alert">Could not reach the backend: {loadErr}</p>}
        <label>Site under test
          <select value={selected} onChange={e => setSelected(e.target.value)} disabled={!dashes}>
            {!dashes && <option>Loading…</option>}
            {dashes?.map(d => <option key={d.name} value={d.name}>{d.up ? "●" : "○"} {d.name} ({d.base_url})</option>)}
            <option value={NEW}>+ Register a new dashboard…</option>
          </select>
        </label>
        {dash && (
          <div className="tags" style={{ marginTop: 10 }}>
            <span className={`tag ${dash.up ? "gold" : "warn"}`}>{dash.up ? "Running" : "Not reachable: start it with npm run dev"}</span>
            <span className="tag">{dash.can_reset ? "Snapshot reset configured" : "No reset configured"}</span>
            <span className="tag">{dash.verification_queries.length} database check(s)</span>
          </div>
        )}
        <p className="hint">Only owned or staging sites, with test accounts and synthetic data.</p>

        {registering && (
          <fieldset style={{ marginTop: 14 }}>
            <legend>Register a new dashboard</legend>
            <div className="row">
              <label>Name <input value={nName} onChange={e => setNName(e.target.value)} placeholder="shop_admin" /></label>
              <label className="grow">Base URL <input value={nUrl} onChange={e => setNUrl(e.target.value)} /></label>
              <label className="grow">Reset URL (optional) <input value={nReset} onChange={e => setNReset(e.target.value)} placeholder="http://localhost:4000/api/reset" /></label>
            </div>
            <p className="hint">The reset URL is called with POST before every run to restore the seed data. Without one, runs cannot start from a clean state. Passwords are kept only in your local, git-ignored <code>backend/config/dashboards.json</code>.</p>
            <div className="cols">
              {nRoles.map((r, i) => (
                <fieldset key={i}>
                  <legend>Role {i + 1}</legend>
                  <label>Role name <input value={r.role} onChange={e => setNRole(i, { role: e.target.value })} /></label>
                  <label>Test username <input value={r.username} onChange={e => setNRole(i, { username: e.target.value })} autoComplete="off" /></label>
                  <label>Test password <input type="password" value={r.password} onChange={e => setNRole(i, { password: e.target.value })} autoComplete="new-password" /></label>
                  <label>Login page <input value={r.login_url} onChange={e => setNRole(i, { login_url: e.target.value })} /></label>
                  <label>Start page after login <input value={r.start_path} onChange={e => setNRole(i, { start_path: e.target.value })} /></label>
                  <button type="button" className="secondary" onClick={() => setNRoles(rs => rs.filter((_, j) => j !== i))} disabled={nRoles.length < 2}>Remove role</button>
                </fieldset>
              ))}
            </div>
            <div className="buttons">
              <button type="button" className="secondary" onClick={() => setNRoles(rs => [...rs, emptyNewRole()])}>+ Add role</button>
              <button type="button" onClick={register} disabled={!regValid}>Register dashboard</button>
            </div>
            {!regValid && <p className="hint">Name: lowercase letters, digits or _, starting with a letter. Base URL must start with http:// or https://.</p>}
            {regMsg && <p role="alert">{regMsg}</p>}
          </fieldset>
        )}
      </section>

      {!registering && dash && (
        <>
          <section className="panel">
            <h2>Roles</h2>
            <p className="hint">Loaded from <strong>{dash.name}</strong>. Login credentials are already stored, so there is nothing to retype. Set how each role reads and uses the interface.</p>
            <div className="cols">
              {roles.map((r, i) => (
                <fieldset key={i}>
                  <legend>{r.role || `Role ${i + 1}`}</legend>
                  <div className="tags">
                    <span className={`tag ${r.has_login ? "gold" : "warn"}`}>{r.has_login ? `Login: ${r.username}` : "No login configured"}</span>
                  </div>
                  <label>Name <input value={r.role} onChange={e => setRole(i, { role: e.target.value })} /></label>
                  <label>Literacy <select value={r.literacy} onChange={e => setRole(i, { literacy: e.target.value as Level })}>{LEVELS.map(l => <option key={l}>{l}</option>)}</select></label>
                  <label>Digital skill <select value={r.digital_skill} onChange={e => setRole(i, { digital_skill: e.target.value as Level })}>{LEVELS.map(l => <option key={l}>{l}</option>)}</select></label>
                  <label>Constraints (comma separated) <input value={r.constraints} onChange={e => setRole(i, { constraints: e.target.value })} placeholder="mobile use, weak eyesight" /></label>
                  <button type="button" className="secondary" onClick={() => setRoles(rs => rs.filter((_, j) => j !== i))}>Remove role</button>
                </fieldset>
              ))}
            </div>
            <div className="buttons">
              <button type="button" className="secondary" onClick={() => setRoles(rs => [...rs, { role: "", literacy: "medium", digital_skill: "medium", constraints: "", has_login: false, username: "" }])}>+ Add role</button>
            </div>
          </section>

          <section className="panel">
            <h2>Tasks and expected outcomes</h2>
            {templates.length > 0 && (
              <label>Start from an existing task
                <select value="" onChange={e => { const t = templates.find(x => x.task_id === e.target.value); if (t) addTask(t); }}>
                  <option value="">Choose a template ({templates.length} for this dashboard)…</option>
                  {templates.map(t => <option key={t.task_id} value={t.task_id}>[{t.role}] {t.description}</option>)}
                </select>
              </label>
            )}
            {tasks.map((t, i) => {
              const probe = probes[t.task_id];
              const bad = jsonError(t);
              return (
                <fieldset key={t.task_id} className="row">
                  <legend>{t.task_id}</legend>
                  <label>Role <select value={t.role} onChange={e => setTask(i, { role: e.target.value })}>{roles.map((r, j) => <option key={j}>{r.role}</option>)}</select></label>
                  <label className="grow">Task in plain English <input value={t.description} onChange={e => setTask(i, { description: e.target.value })} placeholder="Submit your answer for Functions Quiz" /></label>
                  <label>Outcome type <select value={t.type} onChange={e => setTask(i, { type: e.target.value as OutcomeType, value: e.target.value === "db" ? '{"query_id": "", "params": {}}' : "" })}>
                    <option value="url">URL</option><option value="text">Text on page</option><option value="db">Database row</option><option value="judge">Judge (model decides)</option></select></label>
                  <label className="grow">{t.type === "db" ? "Query and parameters (JSON)" : t.type === "judge" ? "Success criteria" : "Expected outcome"}
                    <input value={t.value} onChange={e => setTask(i, { value: e.target.value })}
                      placeholder={t.type === "url" ? "/student/submitted" : t.type === "text" ? "was submitted" : t.type === "judge" ? "The quiz shows as submitted" : '{"query_id": "submission", "params": {}}'} />
                  </label>
                  <label>Max steps <input type="number" min={5} max={35} value={t.max_steps} onChange={e => setTask(i, { max_steps: Number(e.target.value) })} /></label>
                  <div className="buttons">
                    <button type="button" className="secondary" onClick={() => testOutcome(t)} disabled={!t.value.trim() || !!bad || probe === "running" || !dash.up}>
                      {probe === "running" ? "Testing…" : "Test outcome"}
                    </button>
                    <button type="button" className="secondary" aria-label={`Remove task ${t.task_id}`} onClick={() => setTasks(ts => ts.filter((_, j) => j !== i))}>Remove</button>
                  </div>
                  {bad && <p className="hint" role="alert">Outcome JSON {bad}.{dash.verification_queries.length > 0 && ` Available queries: ${dash.verification_queries.join(", ")}.`}</p>}
                  {probe && probe !== "running" && (
                    <p role="status" className="hint"><span className={`tag ${probe.ok ? "gold" : "warn"}`}>{probe.ok ? "OK" : probe.status.replace(/_/g, " ")}</span> {probe.message}</p>
                  )}
                </fieldset>
              );
            })}
            <div className="buttons">
              <button type="button" onClick={() => addTask()}>+ Add task</button>
            </div>
            {!dash.up && <p className="hint">Start {dash.name} to enable “Test outcome”.</p>}
          </section>

          <section className="panel">
            <h2>Persona spec</h2>
            <button type="button" onClick={draftSpecs} disabled={!tasksValid || !rolesValid}>Draft persona spec</button>
            {!tasksValid && <p className="hint">Add at least one task, each with an expected outcome and between 5 and 35 steps, first.</p>}
            {!rolesValid && <p className="hint">Each role needs a unique name.</p>}
            <p className="hint">The narrative is a template placeholder until the persona-spec builder is connected; edit nothing here that you have not read.</p>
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
                          <input type="checkbox" checked={s.confirmed_by_owner}
                            onChange={e => setSpecs(ss => ss!.map((x, j) => (j === i ? { ...x, confirmed_by_owner: e.target.checked } : x)))} />
                          This persona is correct
                        </label>
                      </article>
                    </TiltCard>
                  ))}
                </div>
                <div className="buttons">
                  <button type="button" className="secondary" onClick={() => save(false)} disabled={!specs.every(s => s.confirmed_by_owner)}>Save tasks and personas</button>
                  <button type="button" onClick={() => save(true)} disabled={!specs.every(s => s.confirmed_by_owner)}>Save and run →</button>
                  {didSave && <a href="/runs" className="btn gold">Go to Runs →</a>}
                </div>
                {saved && <p role="status">{saved}</p>}
                <p className="hint">Saved tasks and personas are used by the run launcher on the Runs page and by <code>scripts/run_experiment.py</code>.</p>
              </>
            )}
          </section>
        </>
      )}
    </>
  );
}
