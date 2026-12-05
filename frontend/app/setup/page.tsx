"use client";
// Setup: a five-step wizard (Dashboard, Roles, Tasks, Personas, Launch) with a live summary rail.
// shortcut: persona drafts are a local template placeholder; switch to POST /persona-specs/draft (T5) when its owner form is final.
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { TiltCard } from "@/components/TiltCard";
import { api, post } from "@/lib/api";
import type { Level, PersonaSpec, Task } from "@/lib/types";
import css from "./setup.module.css";

type DashRole = { role: string; has_login: boolean; username: string; start_path: string };
type Dash = { name: string; base_url: string; up: boolean; can_reset: boolean; verification_queries: string[]; roles: DashRole[] };
type RoleForm = { role: string; literacy: Level; digital_skill: Level; constraints: string; has_login: boolean; username: string };
type OutcomeType = "url" | "text" | "db" | "judge";
// value is plain text for url/text, JSON text for db ({"query_id": ..., "params": {...}}) and the criteria for judge.
type TaskDraft = { task_id: string; role: string; description: string; type: OutcomeType; value: string; max_steps: number };
type Probe = { ok: boolean; status: string; message: string; start_url?: string };
type NewRole = { role: string; username: string; password: string; login_url: string; start_path: string };

const LEVELS = ["low", "medium", "high"] as const;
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

const STEPS = [
  { t: "Dashboard", s: "Site under test" },
  { t: "Roles", s: "Who uses it" },
  { t: "Tasks", s: "What they try" },
  { t: "Personas", s: "Confirm profiles" },
  { t: "Launch", s: "Save and run" },
] as const;

// What the frozen Persona Engine (primary-v1) actually enforces at each level; shown so the owner knows what a choice means.
const LITERACY_INFO: Record<Level, string> = {
  low: "Reads about 15 words per block. Rare and technical words become [unfamiliar word].",
  medium: "Reads about 40 words per block. Only rare jargon is masked.",
  high: "Reads full text with the common and technical vocabulary visible.",
};
const SKILL_INFO: Record<Level, string> = {
  low: "Icon-only buttons appear as [icon] and hover menus are hidden. Gives up after 2 back-tracks or 15 steps.",
  medium: "Most icons are recognised. Gives up after 4 back-tracks or 25 steps.",
  high: "Sees icons and hover menus. Persists for 6 back-tracks or 35 steps.",
};
const TYPE_LABEL: Record<OutcomeType, string> = { url: "URL", text: "Text on page", db: "Database row", judge: "Judge" };

function Seg<T extends string>({ label, value, options, onChange, names }: { label: string; value: T; options: readonly T[]; onChange: (v: T) => void; names?: Record<string, string> }) {
  return (
    <div className={css.seg} role="radiogroup" aria-label={label}>
      {options.map(o => (
        <button key={o} type="button" role="radio" aria-checked={value === o} onClick={() => onChange(o)}>{names?.[o] ?? o[0].toUpperCase() + o.slice(1)}</button>
      ))}
    </div>
  );
}

export default function Setup() {
  const router = useRouter();
  const [step, setStep] = useState(0);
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
  const [fixReset, setFixReset] = useState("");
  const [fixMsg, setFixMsg] = useState("");

  const reload = useCallback(async (pick?: string) => {
    try {
      const [d, t] = await Promise.all([api<Dash[]>("/dashboards"), api<Task[]>("/tasks")]);
      setDashes(d); setExisting(t); setLoadErr("");
      setSelected(cur => pick ?? (cur && cur !== NEW ? cur : d[0]?.name || ""));
    } catch (e) { setLoadErr(String(e)); }
  }, []);
  useEffect(() => { reload(); }, [reload]);

  const dash = dashes?.find(d => d.name === selected);
  const registering = selected === NEW;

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
  const addTask = (tpl?: Task) => { setSpecs(null); setTasks(ts => [...ts, tpl ? fromTask(tpl, nextId(ts)) :
    { task_id: nextId(ts), role: roles[0]?.role ?? "", description: "", type: "text", value: "", max_steps: 35 }]); };
  const setTask = (i: number, patch: Partial<TaskDraft>) => {
    const id = tasks[i].task_id;
    setTasks(ts => ts.map((t, j) => (j === i ? { ...t, ...patch } : t)));
    setProbes(p => { const q = { ...p }; delete q[id]; return q; });   // an edited outcome needs a new test
    setSpecs(null);
  };
  const setRole = (i: number, patch: Partial<RoleForm>) => {
    const old = roles[i].role;
    if (patch.role !== undefined) setTasks(ts => ts.map(t => (t.role === old ? { ...t, role: patch.role! } : t)));
    setRoles(rs => rs.map((r, j) => (j === i ? { ...r, ...patch } : r)));
    setSpecs(null);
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

  // The experiment contrasts a low-literacy/low-skill persona with a high/high one for every role, so both are always
  // drafted; the level chosen on the Roles step is added as a third persona when it differs from those two.
  const draftSpecs = () => setSpecs(roles.flatMap(r => {
    const constraints = r.constraints.split(",").map(s => s.trim()).filter(Boolean);
    const pairs: [Level, Level][] = [["low", "low"], ["high", "high"]];
    if (!pairs.some(([l, d]) => l === r.literacy && d === r.digital_skill)) pairs.push([r.literacy, r.digital_skill]);
    return pairs.map(([literacy, digital_skill]) => ({ role: r.role, literacy, digital_skill, constraints,
      narrative: `A ${r.role} with ${literacy} literacy and ${digital_skill} digital skill.`, confirmed_by_owner: false }));
  }));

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
  const patchDash = async (body: { reset_url?: string; base_url?: string }) => {
    setFixMsg("");
    try { await api(`/dashboards/${selected}`, { method: "PATCH", body: JSON.stringify(body) }); setFixReset(""); await reload(selected); setFixMsg("Saved."); }
    catch (e) { setFixMsg(String(e)); }
  };
  const setNRole = (i: number, patch: Partial<NewRole>) => setNRoles(rs => rs.map((r, j) => (j === i ? { ...r, ...patch } : r)));

  const tasksValid = tasks.length > 0 && tasks.every(t => t.description.trim() && t.value.trim() && !jsonError(t) && t.role && t.max_steps >= 5 && t.max_steps <= 35);
  const rolesValid = roles.length > 0 && roles.every(r => r.role.trim()) && new Set(roles.map(r => r.role.trim())).size === roles.length;
  const regValid = /^[a-z][a-z0-9_]{1,40}$/.test(nName.trim()) && /^https?:\/\/.+/.test(nUrl.trim()) && nRoles.some(r => r.role.trim());
  const confirmed = !!specs && specs.length > 0 && specs.every(s => s.confirmed_by_owner);
  const testedCount = tasks.filter(t => { const p = probes[t.task_id]; return p && p !== "running" && p.ok; }).length;

  // Furthest step the owner may open: each step needs the previous one to be complete.
  const reach = !dash ? 0 : !rolesValid ? 1 : !tasksValid ? 2 : 3;
  const stepOk = [!!dash, rolesValid, tasksValid, confirmed, didSave];
  const go = (n: number) => { const s = Math.max(0, Math.min(n, 4)); if (s >= 3 && !specs) draftSpecs(); setStep(s); };
  const canNext = step === 0 ? !!dash : step === 1 ? rolesValid : step === 2 ? tasksValid : step === 3 ? confirmed : false;
  const maxOpen = confirmed ? 4 : reach;

  return (
    <>
      <div className="eyebrow">Mission Configuration</div>
      <h1>Setup</h1>
      <p className="hint">Choose the site, describe who uses it, define what they should achieve and confirm each persona. Everything saved here feeds the run launcher.</p>

      <nav className={css.stepper} aria-label="Setup progress">
        {STEPS.map((s, i) => (
          <span key={s.t} style={{ display: "contents" }}>
            <button type="button" disabled={i > maxOpen}
              className={`${css.step} ${i === step ? css.active : ""} ${stepOk[i] && i !== step ? css.done : ""}`}
              aria-current={i === step ? "step" : undefined} onClick={() => go(i)}>
              <span className={css.dot}>{stepOk[i] && i !== step ? "✓" : i + 1}</span>
              <span className={css.stepLabel}><b>{s.t}</b><small>{s.s}</small></span>
            </button>
            {i < STEPS.length - 1 && <span className={`${css.bar} ${stepOk[i] ? css.done : ""}`} aria-hidden="true" />}
          </span>
        ))}
      </nav>

      <div className={css.layout}>
        <div>
          {/* STEP 0: dashboard */}
          {step === 0 && (
            <section className="panel">
              <div className={css.head}><h2>Choose the dashboard</h2></div>
              <p className={css.lede}>The site the persona agents will audit. Only owned or staging sites, with test accounts and synthetic data.</p>
              {loadErr && <p role="alert">Could not reach the backend: {loadErr}</p>}
              <div className={css.grid}>
                {!dashes && !loadErr && <div className={css.empty}>Loading dashboards…</div>}
                {dashes?.map(d => (
                  <button key={d.name} type="button" className={`${css.pick} ${selected === d.name ? css.on : ""}`} aria-pressed={selected === d.name} onClick={() => setSelected(d.name)}>
                    <h3><span className={`${css.status} ${d.up ? css.up : css.down}`} aria-hidden="true" />{d.name}</h3>
                    <span className={css.url}>{d.base_url}</span>
                    <div className={css.chips}>
                      {d.roles.map(r => <span key={r.role} className={`${css.chip} ${r.has_login ? css.gold : css.warn}`}>{r.role}</span>)}
                    </div>
                    <div className={css.chips}>
                      <span className={`${css.chip} ${d.up ? css.ok : css.warn}`}>{d.up ? "Running" : "Not reachable"}</span>
                      <span className={css.chip}>{d.can_reset ? "Snapshot reset" : "No reset"}</span>
                      <span className={css.chip}>{d.verification_queries.length} DB checks</span>
                    </div>
                  </button>
                ))}
                {dashes && (
                  <button type="button" className={`${css.pick} ${css.add} ${registering ? css.on : ""}`} onClick={() => setSelected(NEW)}>
                    <span className={css.plus} aria-hidden="true">+</span>
                    <strong>Register a new dashboard</strong>
                    <span className="hint" style={{ margin: 0 }}>Add any owned or staging site</span>
                  </button>
                )}
              </div>
              {dash && !dash.up && <p className="hint" style={{ marginTop: 14 }}>{dash.name} is not reachable right now. You can still configure it, but outcome tests and runs need it started (<code>npm run dev</code>).</p>}

              {dash && (!dash.can_reset || !dash.up) && (
                <div className={css.card} style={{ marginTop: 18 }}>
                  <h3 style={{ margin: 0 }}>Make {dash.name} ready to run</h3>
                  {!dash.up && <p className="hint" style={{ margin: 0 }}>Nothing answers at <code>{dash.base_url}</code>. Start the site, or correct its address below.</p>}
                  {!dash.can_reset && <p className="hint" style={{ margin: 0 }}>No reset URL is configured. Every run must start from the same clean data, so runs cannot start until this site exposes a reset endpoint (called with POST) and you enter it here.</p>}
                  <div className={css.two} style={{ gridTemplateColumns: "1fr 1fr" }}>
                    <label className={css.field}><span>Base URL</span><input defaultValue={dash.base_url} key={dash.base_url} onBlur={e => { if (e.target.value.trim() && e.target.value.trim() !== dash.base_url) patchDash({ base_url: e.target.value.trim() }); }} /></label>
                    <label className={css.field}><span>Reset URL</span><input value={fixReset} onChange={e => setFixReset(e.target.value)} placeholder={`${dash.base_url}/api/reset`} /></label>
                  </div>
                  <div className={css.toolbar} style={{ marginTop: 0 }}>
                    <button type="button" className="secondary" onClick={() => patchDash({ reset_url: fixReset.trim() })} disabled={!/^https?:\/\/.+/.test(fixReset.trim())}>Save reset URL</button>
                    <button type="button" className="secondary" onClick={() => reload(selected)}>Re-check</button>
                    {fixMsg && <span className="hint" style={{ margin: 0 }} role="status">{fixMsg}</span>}
                  </div>
                </div>
              )}

              {registering && (
                <div className={css.card} style={{ marginTop: 18 }}>
                  <h3 style={{ margin: 0 }}>New dashboard</h3>
                  <div className={css.two} style={{ gridTemplateColumns: "180px 1fr 1fr" }}>
                    <label className={css.field}><span>Name</span><input value={nName} onChange={e => setNName(e.target.value)} placeholder="shop_admin" /></label>
                    <label className={css.field}><span>Base URL</span><input value={nUrl} onChange={e => setNUrl(e.target.value)} /></label>
                    <label className={css.field}><span>Reset URL (optional)</span><input value={nReset} onChange={e => setNReset(e.target.value)} placeholder="http://localhost:4000/api/reset" /></label>
                  </div>
                  <p className="hint" style={{ margin: 0 }}>The reset URL is called with POST before every run to restore the seed data. Passwords stay in your local, git-ignored <code>backend/config/dashboards.json</code>.</p>
                  <div className={css.grid}>
                    {nRoles.map((r, i) => (
                      <div key={i} className={css.card}>
                        <div className={css.cardHead}>
                          <span className={css.avatar} aria-hidden="true">{(r.role || "?")[0]}</span>
                          <label className={css.field} style={{ flex: 1 }}><span>Role name</span><input value={r.role} onChange={e => setNRole(i, { role: e.target.value })} /></label>
                        </div>
                        <label className={css.field}><span>Test username</span><input value={r.username} onChange={e => setNRole(i, { username: e.target.value })} autoComplete="off" /></label>
                        <label className={css.field}><span>Test password</span><input type="password" value={r.password} onChange={e => setNRole(i, { password: e.target.value })} autoComplete="new-password" /></label>
                        <label className={css.field}><span>Login page</span><input value={r.login_url} onChange={e => setNRole(i, { login_url: e.target.value })} /></label>
                        <label className={css.field}><span>Start page after login</span><input value={r.start_path} onChange={e => setNRole(i, { start_path: e.target.value })} /></label>
                        <button type="button" className="secondary" onClick={() => setNRoles(rs => rs.filter((_, j) => j !== i))} disabled={nRoles.length < 2}>Remove role</button>
                      </div>
                    ))}
                  </div>
                  <div className={css.toolbar}>
                    <button type="button" className="secondary" onClick={() => setNRoles(rs => [...rs, emptyNewRole()])}>+ Add role</button>
                    <button type="button" onClick={register} disabled={!regValid}>Register dashboard</button>
                  </div>
                  {!regValid && <p className="hint" style={{ margin: 0 }}>Name: lowercase letters, digits or _, starting with a letter. Base URL must start with http:// or https://.</p>}
                  {regMsg && <p role="alert" style={{ margin: 0 }}>{regMsg}</p>}
                </div>
              )}
            </section>
          )}

          {/* STEP 1: roles */}
          {step === 1 && dash && (
            <section className="panel">
              <div className={css.head}><h2>Roles of {dash.name}</h2></div>
              <p className={css.lede}>Login credentials are already stored, so there is nothing to retype. Set how well each role reads and handles the interface: the Persona Engine enforces these limits in code, not just in the prompt.</p>
              <div className={css.grid}>
                {roles.map((r, i) => (
                  <div key={i} className={css.card}>
                    <div className={css.cardHead}>
                      <span className={css.avatar} aria-hidden="true">{(r.role || "?")[0]}</span>
                      <div style={{ flex: 1, minWidth: 0 }}>
                        <input aria-label="Role name" value={r.role} onChange={e => setRole(i, { role: e.target.value })} />
                      </div>
                    </div>
                    <div className={css.chips}>
                      <span className={`${css.chip} ${r.has_login ? css.ok : css.warn}`}>{r.has_login ? `Login stored: ${r.username}` : "No login configured"}</span>
                    </div>
                    <div className={css.field}><span>Reading literacy</span>
                      <Seg label={`${r.role} literacy`} value={r.literacy} options={LEVELS} onChange={v => setRole(i, { literacy: v })} />
                      <p className={css.explain}>{LITERACY_INFO[r.literacy]}</p>
                    </div>
                    <div className={css.field}><span>Digital skill</span>
                      <Seg label={`${r.role} digital skill`} value={r.digital_skill} options={LEVELS} onChange={v => setRole(i, { digital_skill: v })} />
                      <p className={css.explain}>{SKILL_INFO[r.digital_skill]}</p>
                    </div>
                    <label className={css.field}><span>Constraints (comma separated)</span>
                      <input value={r.constraints} onChange={e => setRole(i, { constraints: e.target.value })} placeholder="mobile use, weak eyesight" /></label>
                    <button type="button" className="secondary" onClick={() => { setRoles(rs => rs.filter((_, j) => j !== i)); setSpecs(null); }}>Remove role</button>
                  </div>
                ))}
              </div>
              <div className={css.toolbar}>
                <button type="button" className="secondary" onClick={() => { setSpecs(null); setRoles(rs => [...rs, { role: "", literacy: "medium", digital_skill: "medium", constraints: "", has_login: false, username: "" }]); }}>+ Add role</button>
              </div>
              {!rolesValid && <p className="hint">Each role needs a unique name.</p>}
            </section>
          )}

          {/* STEP 2: tasks */}
          {step === 2 && dash && (
            <section className="panel">
              <div className={css.head}><h2>Tasks and expected outcomes</h2></div>
              <p className={css.lede}>Success is judged only by the end state, never by the path. Write what the user should achieve, then state the outcome that proves it. Use <strong>Test outcome</strong> to check it against the live site before spending any tokens.</p>
              {templates.length > 0 && (
                <label className={css.field}><span>Start from an existing task</span>
                  <select value="" onChange={e => { const t = templates.find(x => x.task_id === e.target.value); if (t) addTask(t); }}>
                    <option value="">Choose a template ({templates.length} for this dashboard)…</option>
                    {templates.map(t => <option key={t.task_id} value={t.task_id}>[{t.role}] {t.description}</option>)}
                  </select>
                </label>
              )}
              <div style={{ display: "flex", flexDirection: "column", gap: 14, marginTop: 14 }}>
                {tasks.length === 0 && <div className={css.empty}>No tasks yet. Add one below{templates.length > 0 ? " or start from a template" : ""}.</div>}
                {tasks.map((t, i) => {
                  const probe = probes[t.task_id];
                  const bad = jsonError(t);
                  const done = probe && probe !== "running" ? probe : null;
                  return (
                    <div key={t.task_id} className={`${css.task} ${done ? (done.ok ? css.good : css.badc) : ""}`}>
                      <div className={css.taskTop}>
                        <span className={css.taskId}>{t.task_id}</span>
                        <div className={css.chips}>
                          <label className={css.field} style={{ flexDirection: "row", alignItems: "center", gap: 8 }}><span>Role</span>
                            <select value={t.role} onChange={e => setTask(i, { role: e.target.value })}>{roles.map((r, j) => <option key={j}>{r.role}</option>)}</select></label>
                          <label className={css.field} style={{ flexDirection: "row", alignItems: "center", gap: 8 }}><span>Max steps</span>
                            <input type="number" style={{ width: 80 }} min={5} max={35} value={t.max_steps} onChange={e => setTask(i, { max_steps: Number(e.target.value) })} /></label>
                          <button type="button" className="secondary" aria-label={`Remove task ${t.task_id}`} onClick={() => { setTasks(ts => ts.filter((_, j) => j !== i)); setSpecs(null); }}>Remove</button>
                        </div>
                      </div>
                      <label className={css.field}><span>Task in plain English</span>
                        <input value={t.description} onChange={e => setTask(i, { description: e.target.value })} placeholder="Submit your answer for Functions Quiz" /></label>
                      <div className={css.field}><span>Outcome that proves success</span>
                        <Seg label="Outcome type" names={TYPE_LABEL} value={t.type} options={["url", "text", "db", "judge"] as const}
                          onChange={v => setTask(i, { type: v, value: v === "db" ? '{"query_id": "", "params": {}}' : "" })} />
                      </div>
                      <label className={css.field}><span>{t.type === "db" ? `Query and parameters (JSON). Available: ${dash.verification_queries.join(", ") || "none"}` : t.type === "judge" ? "Success criteria for the judge" : t.type === "url" ? "URL the user must reach" : "Text that must appear"}</span>
                        <input value={t.value} onChange={e => setTask(i, { value: e.target.value })}
                          placeholder={t.type === "url" ? "/student/submitted" : t.type === "text" ? "was submitted" : t.type === "judge" ? "The quiz shows as submitted" : '{"query_id": "submission", "params": {}}'} />
                      </label>
                      {bad && <p className="hint" role="alert" style={{ margin: 0 }}>Outcome JSON {bad}.</p>}
                      <div className={css.toolbar} style={{ marginTop: 0 }}>
                        <button type="button" className="secondary" onClick={() => testOutcome(t)} disabled={!t.value.trim() || !!bad || probe === "running" || !dash.up}>
                          {probe === "running" ? "Testing…" : "Test outcome"}
                        </button>
                        {!dash.up && <span className="hint" style={{ margin: 0 }}>Start {dash.name} to enable testing.</span>}
                      </div>
                      {done && (
                        <div className={`${css.result} ${done.ok ? css.ok : css.bad}`} role="status">
                          <span className={`${css.chip} ${done.ok ? css.ok : css.warn}`}>{done.ok ? "Valid" : done.status.replace(/_/g, " ")}</span>
                          <span>{done.message}</span>
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
              <div className={css.toolbar}>
                <button type="button" onClick={() => addTask()}>+ Add task</button>
              </div>
              {!tasksValid && tasks.length > 0 && <p className="hint">Every task needs a description, an outcome and between 5 and 35 steps.</p>}
            </section>
          )}

          {/* STEP 3: personas */}
          {step === 3 && dash && (
            <section className="panel">
              <div className={css.head}><h2>Confirm the personas</h2></div>
              <p className={css.lede}>Every role gets a low-literacy/low-skill and a high/high persona, the pair the experiment compares, plus your chosen level if it differs. Tick every card to confirm it is a fair description. The narrative is a template placeholder until the persona-spec builder is connected.</p>
              <div className={css.grid}>
                {specs?.map((s, i) => (
                  <TiltCard key={i} className={css.card} intensity={4}>
                    <article style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                      <div className={css.cardHead}>
                        <span className={css.avatar} aria-hidden="true">{s.role[0]}</span>
                        <h3 style={{ margin: 0 }}>{s.role}</h3>
                      </div>
                      <div className={css.chips}>
                        <span className={`${css.chip} ${css.gold}`}>Literacy: {s.literacy}</span>
                        <span className={`${css.chip} ${css.gold}`}>Digital: {s.digital_skill}</span>
                        {s.constraints.map(c => <span key={c} className={css.chip}>{c}</span>)}
                      </div>
                      <p style={{ margin: 0 }}>{s.narrative}</p>
                      <p className={css.explain}>{LITERACY_INFO[s.literacy]} {SKILL_INFO[s.digital_skill]}</p>
                      <label className="inline">
                        <input type="checkbox" checked={s.confirmed_by_owner}
                          onChange={e => setSpecs(ss => ss!.map((x, j) => (j === i ? { ...x, confirmed_by_owner: e.target.checked } : x)))} />
                        This persona is correct
                      </label>
                    </article>
                  </TiltCard>
                ))}
              </div>
            </section>
          )}

          {/* STEP 4: launch */}
          {step === 4 && dash && (
            <section className="panel">
              <div className={css.head}><h2>Review and launch</h2></div>
              <p className={css.lede}>Check the summary, save it, and continue to the run launcher.</p>
              <div className={css.card} style={{ marginBottom: 16 }}>
                <h3 style={{ margin: 0 }}>Before you run</h3>
                <div className={css.chips}>
                  <span className={`${css.chip} ${dash.up ? css.ok : css.bad}`}>{dash.up ? "Site is running" : "Site is not running"}</span>
                  <span className={`${css.chip} ${dash.can_reset ? css.ok : css.bad}`}>{dash.can_reset ? "Reset configured" : "No reset URL: runs cannot start"}</span>
                  <span className={`${css.chip} ${testedCount === tasks.length ? css.ok : css.warn}`}>{testedCount}/{tasks.length} outcomes tested</span>
                </div>
                <ol className={css.explain} style={{ margin: 0, paddingLeft: 18, minHeight: 0 }}>
                  <li>Save here, then open <strong>Runs</strong> and press Launch. Each run resets the site, logs in as the role and lets the persona agent try the task through the Persona Engine.</li>
                  <li>Every step is recorded with a screenshot. Success is judged from the end state.</li>
                  <li>Results appear on <strong>Runs</strong> (status, cost) and <strong>Results</strong>; problems the agent reported appear on <strong>Review</strong> with a replay.</li>
                </ol>
              </div>
              <table className={css.review}>
                <thead><tr><th>Task</th><th>Role</th><th>Outcome</th><th>Steps</th><th>Tested</th></tr></thead>
                <tbody>
                  {tasks.map(t => {
                    const p = probes[t.task_id];
                    return (
                      <tr key={t.task_id}>
                        <td><span className={css.taskId}>{t.task_id}</span> {t.description}</td>
                        <td>{t.role}</td>
                        <td><strong>{TYPE_LABEL[t.type]}</strong>: <span className="mono">{t.value}</span></td>
                        <td>{t.max_steps}</td>
                        <td>{p && p !== "running" ? <span className={`${css.chip} ${p.ok ? css.ok : css.warn}`}>{p.ok ? "Valid" : "Check"}</span> : <span className={css.chip}>Not tested</span>}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              <div className={css.toolbar}>
                <button type="button" className="secondary" onClick={() => save(false)}>Save tasks and personas</button>
                <button type="button" onClick={() => save(true)}>Save and run →</button>
                {didSave && <a href="/runs" className="btn gold">Go to Runs →</a>}
              </div>
              {saved && <p role="status">{saved}</p>}
              <p className="hint">Saved tasks and personas are used by the run launcher on the Runs page and by <code>scripts/run_experiment.py</code>.</p>
            </section>
          )}

          <div className={css.actions}>
            <button type="button" className="secondary" onClick={() => go(step - 1)} disabled={step === 0}>← Back</button>
            <div className="right" style={{ display: "flex", gap: 10, alignItems: "center" }}>
              {step < 4 && !canNext && <span className="hint" style={{ margin: 0 }}>{step === 0 ? "Pick a dashboard to continue." : step === 1 ? "Each role needs a unique name." : step === 2 ? "Complete every task to continue." : "Confirm every persona to continue."}</span>}
              {step < 4 && <button type="button" onClick={() => go(step + 1)} disabled={!canNext || (step === 0 && registering)}>Continue →</button>}
            </div>
          </div>
        </div>

        {/* summary rail */}
        <aside className={css.rail} aria-label="Setup summary">
          <h3>Mission</h3>
          <div className={css.name}>{dash?.name ?? (registering ? "New dashboard" : "No dashboard yet")}</div>
          {dash && <div className={css.sub}>{dash.base_url}</div>}
          <ul className={css.check}>
            <li className={dash ? css.ok : ""}><span className={css.tick}>{dash ? "✓" : ""}</span>Dashboard {dash ? (dash.up ? "running" : "selected") : "not chosen"}</li>
            <li className={rolesValid ? css.ok : ""}><span className={css.tick}>{rolesValid ? "✓" : ""}</span>{roles.length} role{roles.length === 1 ? "" : "s"} configured</li>
            <li className={tasksValid ? css.ok : ""}><span className={css.tick}>{tasksValid ? "✓" : ""}</span>{tasks.length} task{tasks.length === 1 ? "" : "s"} defined</li>
            <li className={tasks.length > 0 && testedCount === tasks.length ? css.ok : ""}><span className={css.tick}>{tasks.length > 0 && testedCount === tasks.length ? "✓" : ""}</span>{testedCount}/{tasks.length} outcomes tested</li>
            <li className={confirmed ? css.ok : ""}><span className={css.tick}>{confirmed ? "✓" : ""}</span>Personas {confirmed ? "confirmed" : "awaiting confirmation"}</li>
            <li className={didSave ? css.ok : ""}><span className={css.tick}>{didSave ? "✓" : ""}</span>{didSave ? "Saved" : "Not saved yet"}</li>
          </ul>
          <p className={css.note}>Persona limits come from the frozen Persona Engine configuration <code>primary-v1</code>. Parameters are experimental starting values, not facts about real people.</p>
        </aside>
      </div>
    </>
  );
}
