"use client";
// Setup in three steps: Site, Tasks (with AI autofill), Launch. Personas are created for the owner (a low and a high pair
// per role, the contrast the experiment needs) and confirmed with one tick; the last step saves everything and starts the run.
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, post } from "@/lib/api";
import type { Level, PersonaSpec, Task } from "@/lib/types";
import css from "./setup.module.css";

type DashRole = { role: string; has_login: boolean; username: string; start_path: string };
type Dash = { results?: Record<string, { ok: boolean; message: string; created?: { username: string; password: string } }>; name: string; label: string; base_url: string; up: boolean; can_reset: boolean; reset_mode: string; verification_queries: string[]; roles: DashRole[] };
type OutcomeType = "url" | "text" | "db" | "judge";
// value is plain text for url/text, JSON text for db ({"query_id": ..., "params": {...}}) and the criteria for judge.
type TaskDraft = { task_id: string; role: string; description: string; type: OutcomeType; value: string; max_steps: number; ai?: boolean };
type Probe = { ok: boolean; status: string; message: string };
type Found = { address: string; port: number; name: string; description: string; has_login: boolean; roles: string[] };
type Question = { id: string; text: string; options: { id: string; label: string }[] };
type Described = { persona: PersonaSpec & { persona_id: string }; explanation: { literacy: string; digital_skill: string } };
type NewRole = { role: string; username: string; password: string; signup: boolean };
type Suggest = { tasks: { role: string; description: string; criteria: string }[]; roles_failed: Record<string, string>; model: string };
type ExpStatus = { status: string; run_counts: Record<string, number>; cost_so_far: number | null };

const NEW = "__new__";
const isLocalAddress = (a: string) => /^(https?:\/\/)?(localhost|127\.|0\.0\.0\.0|10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|[\w-]+\.local)/i.test(a.trim());
const emptyNewRole = (role = ""): NewRole => ({ role, username: "", password: "", signup: true });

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
  { t: "Site", s: "What to test" },
  { t: "Testers", s: "Who tests it" },
  { t: "Tasks", s: "What users try" },
  { t: "Launch", s: "Confirm and run" },
] as const;

// What the frozen Persona Engine (primary-v1) actually enforces; shown so the owner knows what the two personas mean.
const PERSONA_INFO: Record<"low" | "high", string> = {
  low: "Reads about 15 words per block, rare words become [unfamiliar word], icon-only buttons appear as [icon], hover menus are hidden, and gives up after 2 back-tracks or 15 steps.",
  high: "Reads full text, sees icons and hover menus, and persists for up to 6 back-tracks or 35 steps.",
};
const TYPE_LABEL: Record<OutcomeType, string> = { url: "URL", text: "Text on page", db: "Database row", judge: "In words" };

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
  const [tasks, setTasks] = useState<TaskDraft[]>([]);
  const [probes, setProbes] = useState<Record<string, Probe | "running">>({});
  const [advanced, setAdvanced] = useState<Record<string, boolean>>({});
  const [confirmed, setConfirmed] = useState(false);
  const [suggesting, setSuggesting] = useState(false);
  const [suggestMsg, setSuggestMsg] = useState("");
  const [launchErr, setLaunchErr] = useState("");
  const [launching, setLaunching] = useState(false);
  const [eid, setEid] = useState<{ id: string; planned: number } | null>(null);
  const [status, setStatus] = useState<ExpStatus | null>(null);

  // register-new form
  const [nUrl, setNUrl] = useState("");
  const [found, setFound] = useState<Found[] | null>(null);
  const [looking, setLooking] = useState(false);
  const [pick, setPick] = useState<Found | null>(null);
  const [manual, setManual] = useState(false);
  const [permission, setPermission] = useState(false);
  const [mode, setMode] = useState<"pair" | "described">("pair");
  const [questions, setQuestions] = useState<Question[] | null>(null);
  const [answers, setAnswers] = useState<Record<string, Record<string, string>>>({});
  const [goals, setGoals] = useState<Record<string, string>>({});
  const [described, setDescribed] = useState<Record<string, Described | null>>({});
  const [nRoles, setNRoles] = useState<NewRole[]>([emptyNewRole("user")]);
  const [regMsg, setRegMsg] = useState("");
  const [connecting, setConnecting] = useState(false);
  const [created, setCreated] = useState<string[]>([]);
  const [fixMsg, setFixMsg] = useState("");
  const taskSeq = useRef(0);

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
  const roleNames = dash?.roles.map(r => r.role) ?? [];

  // Choosing a different dashboard clears everything that belonged to the previous one.
  useEffect(() => {
    setTasks([]); setProbes({}); setAdvanced({}); setConfirmed(false); setSuggestMsg(""); setAnswers({}); setGoals({}); setDescribed({}); setMode("pair"); setLaunchErr(""); setEid(null); setStatus(null);
  }, [selected]);

  useEffect(() => {
    if (!eid) return;
    const poll = () => api<ExpStatus>(`/experiments/${eid.id}`).then(setStatus).catch(() => undefined);
    poll();
    const t = setInterval(poll, 3000);
    return () => clearInterval(t);
  }, [eid]);

  // Looking for the owner's own site: scan this computer and let AI name what it finds, so no address has to be typed.
  const look = useCallback(async () => {
    setLooking(true); setFound(null); setPick(null);
    try { setFound((await api<{ sites: Found[] }>("/dashboards/discover")).sites); }
    catch { setFound([]); }
    finally { setLooking(false); }
  }, []);
  useEffect(() => { if (selected === NEW && found === null && !looking) look(); }, [selected, found, looking, look]);
  const choose = (f: Found) => {
    setPick(f); setNUrl(f.address); setRegMsg("");
    setNRoles(f.has_login ? (f.roles.length ? f.roles : ["user"]).map(r => emptyNewRole(r.toLowerCase())) : [emptyNewRole("visitor")]);
  };

  useEffect(() => {
    if (mode === "described" && !questions) api<{ questions: Question[] }>("/personas/interview/questions").then(r => setQuestions(r.questions)).catch(() => undefined);
  }, [mode, questions]);
  const answersKey = JSON.stringify([answers, goals]);
  useEffect(() => {
    if (mode !== "described" || !questions || !selected || selected === NEW) return;
    let stale = false;
    for (const role of roleNames) {
      const a = answers[role] ?? {};
      if (questions.some(q => !a[q.id])) { setDescribed(d => (d[role] ? { ...d, [role]: null } : d)); continue; }
      post<Described>("/personas/interview", { name: role, answers: a, goal: goals[role] ?? "", dashboard: selected })
        .then(r => { if (!stale) setDescribed(d => ({ ...d, [role]: r })); })
        .catch(() => { if (!stale) setDescribed(d => ({ ...d, [role]: null })); });
    }
    return () => { stale = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [answersKey, mode, questions, selected]);

  // A site without a reset setting simply runs without a data reset (labelled as such in results); the owner is not asked.
  useEffect(() => {
    if (dash && !dash.can_reset) api(`/dashboards/${dash.name}`, { method: "PATCH", body: JSON.stringify({ no_reset: true }) }).then(() => reload(dash.name)).catch(() => undefined);
  }, [dash, reload]);

  const templates = existing.filter(t => t.dashboard === selected);
  const newId = () => {
    const used = new Set([...existing.map(t => t.task_id), ...tasks.map(t => t.task_id)]);
    let n = 1 + taskSeq.current;
    while (used.has(`${selected}-${n}`)) n++;
    taskSeq.current = n;
    return `${selected}-${n}`;
  };
  const addBlank = () => setTasks(ts => [...ts, { task_id: newId(), role: roleNames[0] ?? "", description: "", type: "judge", value: "", max_steps: 35 }]);
  const addTemplate = (t: Task) => setTasks(ts => [...ts, fromTask(t, newId())]);
  const setTask = (i: number, patch: Partial<TaskDraft>) => {
    const id = tasks[i].task_id;
    setTasks(ts => ts.map((t, j) => (j === i ? { ...t, ...patch } : t)));
    if ("type" in patch || "value" in patch || "role" in patch) setProbes(p => { const q = { ...p }; delete q[id]; return q; });
  };

  const suggest = async () => {
    setSuggesting(true); setSuggestMsg("");
    try {
      const r = await post<Suggest>(`/dashboards/${selected}/suggest-tasks`, { per_role: 3 });
      const drafts: TaskDraft[] = r.tasks.map(t => ({ task_id: newId(), role: t.role, description: t.description, type: "judge", value: t.criteria, max_steps: 35, ai: true }));
      setTasks(ts => [...ts, ...drafts]);
      const failed = Object.keys(r.roles_failed);
      setSuggestMsg(`Added ${drafts.length} suggested task(s) for ${r.tasks.length ? [...new Set(r.tasks.map(t => t.role))].join(" and ") : "no role"}${failed.length ? `. Could not read: ${failed.join(", ")}` : ""}. Review and edit them below.`);
    } catch (e) { setSuggestMsg(String(e)); }
    finally { setSuggesting(false); }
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

  // The experiment contrasts a low-literacy/low-skill persona with a high/high one for every role.
  const pairPersonas: PersonaSpec[] = roleNames.flatMap(role =>
    (["low", "high"] as Level[]).map(level => ({ role, literacy: level, digital_skill: level, constraints: [],
      narrative: `A ${role} with ${level} literacy and ${level} digital skill.`, confirmed_by_owner: true })));
  const describedList = roleNames.map(r => described[r]).filter((d): d is Described => !!d);
  const testersReady = mode === "pair" || (roleNames.length > 0 && describedList.length === roleNames.length);
  const personas: PersonaSpec[] = mode === "pair" ? pairPersonas : describedList.map(d => ({ ...d.persona, confirmed_by_owner: true }));

  const launch = async () => {
    setLaunching(true); setLaunchErr("");
    try {
      for (const t of tasks) await post("/tasks", toTask(t, selected));
      for (const p of personas) await post("/personas", { ...p, dashboard: selected });
      const r = await post<{ experiment_id: string; planned_runs: number }>("/experiments/launch", {
        dashboards: [selected], name: `setup-${selected}-${Date.now().toString(36)}`.replace(/[^A-Za-z0-9._-]/g, "-").slice(0, 60),
        repetitions: 1, pilot_limit: 30, custom_persona: mode === "described" });
      setEid({ id: r.experiment_id, planned: r.planned_runs }); setStatus(null);
      router.push(`/dashboards?site=${encodeURIComponent(selected)}&exp=${encodeURIComponent(r.experiment_id)}`);
    } catch (e) { setLaunchErr(String(e)); }
    finally { setLaunching(false); }
  };

  const patchDash = async (body: { base_url?: string }) => {
    setFixMsg("");
    try { await api(`/dashboards/${selected}`, { method: "PATCH", body: JSON.stringify(body) }); await reload(selected); setFixMsg("Saved."); }
    catch (e) { setFixMsg(String(e)); }
  };
  // The owner gives an address and test logins; the server finds the login form, signs in and names the site.
  const connect = async () => {
    setRegMsg(""); setConnecting(true);
    try {
      const r = await post<Dash>("/dashboards/connect", { address: nUrl.trim(), display_name: pick?.name || undefined, permission_confirmed: permission,
        roles: nRoles.filter(r => r.role.trim()).map(r => ({ role: r.role.trim(), username: r.signup ? "" : r.username.trim(), password: r.signup ? "" : r.password, signup: r.signup && !!(pick?.has_login || manual) })) });
      const made = Object.entries(r.results || {}).filter(([, v]) => v.created).map(([k, v]) => `${k}: ${v.created!.username} / ${v.created!.password}`);
      setCreated(made);
      await reload(r.name);
    } catch (e) { setRegMsg(String(e).replace(/^Error: \d+ /, "")); }
    finally { setConnecting(false); }
  };
  const setNRole = (i: number, patch: Partial<NewRole>) => setNRoles(rs => rs.map((r, j) => (j === i ? { ...r, ...patch } : r)));

  const tasksValid = tasks.length > 0 && tasks.every(t => t.description.trim() && t.value.trim() && !jsonError(t) && t.role && t.max_steps >= 5 && t.max_steps <= 35);
  const needsPermission = !!nUrl.trim() && !isLocalAddress(nUrl);
  const regValid = (!needsPermission || permission) && /^(https?:\/\/)?[\w.-]+\.?[\w-]*(:\d+)?(\/.*)?$/.test(nUrl.trim()) && nUrl.trim().length > 3 && nRoles.some(r => r.role.trim()) && nRoles.every(r => !r.role.trim() || (r.signup || !!r.username.trim() === !!r.password));
  const siteReady = !!dash && dash.can_reset && roleNames.length > 0;
  const stepOk = [siteReady, siteReady && testersReady, tasksValid, !!eid];
  const stepReady = step === 0 ? siteReady : step === 1 ? testersReady : tasksValid;
  const maxOpen = !siteReady ? 0 : !testersReady ? 1 : !tasksValid ? 2 : 3;
  const canLaunch = !!dash && dash.up && dash.can_reset && tasksValid && confirmed && !launching && !eid;
  const counts = status?.run_counts ?? {};
  const finished = (counts.completed ?? 0) + (counts.failed ?? 0);
  const total = Object.values(counts).reduce((a, b) => a + b, 0) || eid?.planned || 0;
  const tasksByRole = roleNames.map(r => [r, tasks.filter(t => t.role === r).length] as const);

  return (
    <>
      <div className="eyebrow">Mission Configuration</div>
      <h1>Setup</h1>
      <p className="hint">Three steps: pick the site, let AI draft the tasks, then launch. Everything is editable before anything runs.</p>

      <nav className={css.stepper} aria-label="Setup progress">
        {STEPS.map((s, i) => (
          <span key={s.t} style={{ display: "contents" }}>
            <button type="button" disabled={i > maxOpen}
              className={`${css.step} ${i === step ? css.active : ""} ${stepOk[i] && i !== step ? css.done : ""}`}
              aria-current={i === step ? "step" : undefined} onClick={() => setStep(i)}>
              <span className={css.dot}>{stepOk[i] && i !== step ? "✓" : i + 1}</span>
              <span className={css.stepLabel}><b>{s.t}</b><small>{s.s}</small></span>
            </button>
            {i < STEPS.length - 1 && <span className={`${css.bar} ${stepOk[i] ? css.done : ""}`} aria-hidden="true" />}
          </span>
        ))}
      </nav>

      <div className={css.layout}>
        <div>
          {/* STEP 1: site */}
          {step === 0 && (
            <section className="panel">
              <div className={css.head}><h2>Which site should we test?</h2></div>
              <p className={css.lede}>Pick a site below, or let us find yours. You never need to type an address or know any technical details. Only owned or staging sites, with test accounts and synthetic data.</p>
              {loadErr && <p role="alert">Could not reach the backend: {loadErr}</p>}
              <div className={css.grid}>
                {!dashes && !loadErr && <div className={css.empty}>Loading dashboards…</div>}
                {dashes?.map(d => (
                  <button key={d.name} type="button" className={`${css.pick} ${selected === d.name ? css.on : ""}`} aria-pressed={selected === d.name} onClick={() => setSelected(d.name)}>
                    <h3><span className={`${css.status} ${d.up ? css.up : css.down}`} aria-hidden="true" />{d.label}</h3>
                    
                    <div className={css.chips}>
                      {d.roles.map(r => <span key={r.role} className={`${css.chip} ${r.has_login ? css.gold : css.warn}`}>{r.role}</span>)}
                    </div>
                    <div className={css.chips}>
                      <span className={`${css.chip} ${d.up ? css.ok : css.warn}`}>{d.up ? "Running" : "Not reachable"}</span>
                      <span className={css.chip}>{d.reset_mode === "none" || !d.can_reset ? "Fresh browser each run" : "Data reset each run"}</span>
                    </div>
                  </button>
                ))}
                {dashes && (
                  <button type="button" className={`${css.pick} ${css.add} ${registering ? css.on : ""}`} onClick={() => setSelected(NEW)}>
                    <span className={css.plus} aria-hidden="true">+</span>
                    <strong>Add my own site</strong>
                    <span className="hint" style={{ margin: 0 }}>We will find it for you</span>
                  </button>
                )}
              </div>

              {dash && !dash.up && (
                <div className={css.card} style={{ marginTop: 18 }}>
                  <h3 style={{ margin: 0 }}>{dash.label} is not running right now</h3>
                  <p className="hint" style={{ margin: 0 }}>Start it the way you normally do, then press Check again. You need it running to get suggestions and to launch.</p>
                  <div className={css.toolbar} style={{ marginTop: 0 }}>
                    <button type="button" onClick={() => reload(selected)}>Check again</button>
                    {fixMsg && <span className="hint" style={{ margin: 0 }} role="status">{fixMsg}</span>}
                  </div>
                  <details>
                    <summary className="hint">Technical details</summary>
                    <label className={css.field} style={{ marginTop: 8 }}><span>Address</span>
                      <input defaultValue={dash.base_url} key={dash.base_url} onBlur={e => { if (e.target.value.trim() && e.target.value.trim() !== dash.base_url) patchDash({ base_url: e.target.value.trim() }); }} /></label>
                  </details>
                </div>
              )}

              {registering && (
                <div className={css.card} style={{ marginTop: 18 }}>
                  <h3 style={{ margin: 0 }}>Find your site</h3>
                  {looking && <p className="hint" style={{ margin: 0 }} role="status">Looking for sites running on your computer…</p>}
                  {found && found.length > 0 && !pick && <p className="hint" style={{ margin: 0 }}>We found these. Pick yours:</p>}
                  {found && found.length > 0 && (
                    <div className={css.grid}>
                      {found.map(f => (
                        <button key={f.address} type="button" className={`${css.pick} ${pick?.address === f.address ? css.on : ""}`} aria-pressed={pick?.address === f.address} onClick={() => choose(f)}>
                          <h3>{f.name}</h3>
                          <span>{f.description}</span>
                          <div className={css.chips}><span className={`${css.chip} ${f.has_login ? css.gold : ""}`}>{f.has_login ? "Needs a login" : "Open page"}</span></div>
                        </button>
                      ))}
                    </div>
                  )}
                  {found && found.length === 0 && !looking && (
                    <p className="hint" style={{ margin: 0 }}>We could not find a site running on this computer. Start your site the way you normally do, then press Look again.</p>
                  )}
                  <div className={css.toolbar} style={{ marginTop: 0 }}>
                    <button type="button" className="secondary" onClick={look} disabled={looking}>{looking ? "Looking…" : "Look again"}</button>
                    <button type="button" className="secondary" onClick={() => setManual(m => !m)}>{manual ? "Hide" : "Test another website (on the internet)"}</button>
                  </div>
                  {manual && (
                    <label className={css.field}><span>Type the website address, just as you would in a browser. It can be any site you have permission to test</span>
                      <input value={nUrl} onChange={e => { setNUrl(e.target.value); setPick(p => p ?? { address: e.target.value, port: 0, name: "", description: "", has_login: true, roles: [] }); }} placeholder="www.mysite.com or localhost:2099" /></label>
                  )}
                  {needsPermission && (
                    <label className="inline">
                      <input type="checkbox" checked={permission} onChange={e => setPermission(e.target.checked)} />
                      I own this website or have permission to test it. The testers really click buttons and fill in forms, so use a test account, not real customer data.
                    </label>
                  )}
                  {pick && (
                    <>
                      <div className={css.field}><span>{pick.has_login || manual ? `Give us a test account for each kind of user of ${pick.name || "your site"}` : "This page is open to everyone, so no login is needed."}</span></div>
                      <div className={css.grid}>
                        {nRoles.map((r, i) => (
                          <div key={i} className={css.card}>
                            <div className={css.cardHead}>
                              <span className={css.avatar} aria-hidden="true">{(r.role || "?")[0]}</span>
                              <label className={css.field} style={{ flex: 1 }}><span>Kind of user</span><input value={r.role} onChange={e => setNRole(i, { role: e.target.value })} /></label>
                            </div>
                            {(pick.has_login || manual) && (
                              <div className={css.seg} role="radiogroup" aria-label="Account">
                                <button type="button" role="radio" aria-checked={r.signup} onClick={() => setNRole(i, { signup: true })}>Create a test account for me</button>
                                <button type="button" role="radio" aria-checked={!r.signup} onClick={() => setNRole(i, { signup: false })}>I already have one</button>
                              </div>
                            )}
                            {(pick.has_login || manual) && !r.signup && (
                              <>
                                <label className={css.field}><span>Test username or email</span><input value={r.username} onChange={e => setNRole(i, { username: e.target.value })} autoComplete="off" /></label>
                                <label className={css.field}><span>Test password</span><input type="password" value={r.password} onChange={e => setNRole(i, { password: e.target.value })} autoComplete="new-password" /></label>
                              </>
                            )}
                            <button type="button" className="secondary" onClick={() => setNRoles(rs => rs.filter((_, j) => j !== i))} disabled={nRoles.length < 2}>Remove</button>
                          </div>
                        ))}
                      </div>
                      <p className="hint" style={{ margin: 0 }}>Use accounts made for testing. If the site is open to everyone, leave username and password empty: the tester simply visits it. We find the login page, sign in and set everything else up ourselves. Passwords stay on this computer only.</p>
                      <div className={css.toolbar}>
                        <button type="button" className="secondary" onClick={() => setNRoles(rs => [...rs, emptyNewRole()])}>+ Another kind of user</button>
                        <button type="button" onClick={connect} disabled={!regValid || connecting}>{connecting ? "Signing in to check…" : "Connect my site"}</button>
                      </div>
                      {!regValid && <p className="hint" style={{ margin: 0 }}>Give each kind of user a name, plus both username and password (or neither for an open page).</p>}
                    </>
                  )}
                  {regMsg && <p role="alert" style={{ margin: 0 }}>{regMsg}</p>}
                  {created.length > 0 && <p className="hint" style={{ margin: 0 }}>Test account created and saved on this computer. Keep it if you want to sign in yourself: {created.join("; ")}</p>}
                </div>
              )}
            </section>
          )}

          {/* STEP 2: testers */}
          {step === 1 && dash && (
            <section className="panel">
              <div className={css.head}><h2>Who is testing {dash.label}?</h2></div>
              <p className={css.lede}>The tester is an AI that really behaves like the person you describe: what it can read and understand is limited in code, not just in the instructions. Choose the quick comparison, or describe the person in your own words.</p>
              <Seg label="Tester type" value={mode} options={["pair", "described"] as const} names={{ pair: "Typical users: easy vs hard", described: "Describe a specific person" }} onChange={setMode} />
              {mode === "pair" && (
                <div className={css.grid} style={{ marginTop: 16 }}>
                  {(["low", "high"] as const).map(level => (
                    <div key={level} className={css.card}>
                      <div className={css.cardHead}>
                        <span className={css.avatar} aria-hidden="true">{level === "low" ? "L" : "H"}</span>
                        <h3 style={{ margin: 0 }}>{level === "low" ? "Low literacy and digital skill" : "High literacy and digital skill"}</h3>
                      </div>
                      <p className={css.explain}>{PERSONA_INFO[level]}</p>
                    </div>
                  ))}
                </div>
              )}
              {mode === "described" && (
                <div style={{ display: "flex", flexDirection: "column", gap: 16, marginTop: 16 }}>
                  {!questions && <div className={css.empty}>Loading questions…</div>}
                  {questions && roleNames.map(role => {
                    const a = answers[role] ?? {};
                    const d = described[role];
                    const left = questions.filter(q => !a[q.id]).length;
                    return (
                      <div key={role} className={css.card}>
                        <div className={css.cardHead}>
                          <span className={css.avatar} aria-hidden="true">{role[0]}</span>
                          <h3 style={{ margin: 0 }}>Tell us about {role}</h3>
                        </div>
                        {questions.map(q => (
                          <div key={q.id} className={css.field}>
                            <span>{q.text.replace("{name}", role)}</span>
                            <div className={css.seg} role="radiogroup" aria-label={q.text.replace("{name}", role)}>
                              {q.options.map(o => (
                                <button key={o.id} type="button" role="radio" aria-checked={a[q.id] === o.id}
                                  onClick={() => setAnswers(all => ({ ...all, [role]: { ...(all[role] ?? {}), [q.id]: o.id } }))}>{o.label}</button>
                              ))}
                            </div>
                          </div>
                        ))}
                        <label className={css.field}><span>What does {role} want to do on this site? (optional)</span>
                          <input value={goals[role] ?? ""} maxLength={240} onChange={e => setGoals(g => ({ ...g, [role]: e.target.value }))} placeholder="Find a chemistry course and sign up" /></label>
                        {d ? (
                          <div className={`${css.result} ${css.ok}`} role="status">
                            <div>
                              <div className={css.chips}>
                                <span className={`${css.chip} ${css.gold}`}>Reading: {d.persona.literacy}</span>
                                <span className={`${css.chip} ${css.gold}`}>Digital skill: {d.persona.digital_skill}</span>
                                {d.persona.constraints.map(c => <span key={c} className={css.chip}>{c}</span>)}
                              </div>
                              <p className={css.explain} style={{ marginTop: 8 }}>{d.explanation.literacy}. {d.explanation.digital_skill}.</p>
                              <p className={css.explain} style={{ minHeight: 0 }}>{d.persona.narrative}</p>
                            </div>
                          </div>
                        ) : <p className="hint" style={{ margin: 0 }}>{left > 0 ? `${left} question${left === 1 ? "" : "s"} left.` : "Working it out…"}</p>}
                      </div>
                    );
                  })}
                </div>
              )}
            </section>
          )}

          {/* STEP 3: tasks */}
          {step === 2 && dash && (
            <section className="panel">
              <div className={css.head}>
                <h2>What should users try?</h2>
                <button type="button" onClick={suggest} disabled={suggesting || !dash.up} title={dash.up ? "" : "Start the site first"}>
                  {suggesting ? "Reading the site…" : "✦ Suggest tasks with AI"}
                </button>
              </div>
              <p className={css.lede}>The AI logs in as each role, reads what they see and drafts realistic tasks with a plain-English success check. They are drafts: edit, delete or add your own. Success is always judged from the end state, never the path.</p>
              {!dash.up && <p className="hint">Start {dash.name} to use AI suggestions.</p>}
              {suggestMsg && <p role="status" className="hint">{suggestMsg}</p>}
              {templates.length > 0 && (
                <label className={css.field}><span>Or reuse an existing task</span>
                  <select value="" onChange={e => { const t = templates.find(x => x.task_id === e.target.value); if (t) addTemplate(t); }}>
                    <option value="">Choose from {templates.length} saved task(s)…</option>
                    {templates.map(t => <option key={t.task_id} value={t.task_id}>[{t.role}] {t.description}</option>)}
                  </select>
                </label>
              )}
              <div style={{ display: "flex", flexDirection: "column", gap: 14, marginTop: 14 }}>
                {tasks.length === 0 && <div className={css.empty}>No tasks yet. Press <strong>Suggest tasks with AI</strong>, or add one yourself.</div>}
                {tasks.map((t, i) => {
                  const probe = probes[t.task_id];
                  const bad = jsonError(t);
                  const done = probe && probe !== "running" ? probe : null;
                  const adv = !!advanced[t.task_id];
                  return (
                    <div key={t.task_id} className={`${css.task} ${done ? (done.ok ? css.good : css.badc) : ""}`}>
                      <div className={css.taskTop}>
                        <div className={css.chips}>
                          <span className={css.taskId}>{t.task_id}</span>
                          {t.ai && <span className={`${css.chip} ${css.gold}`}>AI draft</span>}
                        </div>
                        <div className={css.chips}>
                          {roleNames.length > 1 && (
                            <label className={css.field} style={{ flexDirection: "row", alignItems: "center", gap: 8 }}><span>Role</span>
                              <select value={t.role} onChange={e => setTask(i, { role: e.target.value })}>{roleNames.map(r => <option key={r}>{r}</option>)}</select></label>
                          )}
                          <button type="button" className="secondary" aria-label={`Remove task ${t.task_id}`} onClick={() => setTasks(ts => ts.filter((_, j) => j !== i))}>Remove</button>
                        </div>
                      </div>
                      <label className={css.field}><span>What should the {t.role || "user"} do?</span>
                        <input value={t.description} onChange={e => setTask(i, { description: e.target.value, ai: false })} placeholder="Book a class for tomorrow morning" /></label>
                      {t.type === "judge" && (
                        <label className={css.field}><span>How do we know it worked?</span>
                          <input value={t.value} onChange={e => setTask(i, { value: e.target.value })} placeholder="The booking appears in My classes" /></label>
                      )}
                      <div>
                        <button type="button" className="secondary" aria-expanded={adv} onClick={() => setAdvanced(a => ({ ...a, [t.task_id]: !adv }))}>
                          {adv ? "Hide exact checks" : "Exact checks and step limit"}
                        </button>
                      </div>
                      {adv && (
                        <>
                          <div className={css.field}><span>Check type</span>
                            <Seg label="Outcome type" names={TYPE_LABEL} value={t.type} options={["judge", "url", "text", "db"] as const}
                              onChange={v => setTask(i, { type: v, value: v === "db" ? '{"query_id": "", "params": {}}' : "" })} />
                          </div>
                          {t.type !== "judge" && (
                            <label className={css.field}><span>{t.type === "db" ? `Query and parameters (JSON). Available: ${dash.verification_queries.join(", ") || "none"}` : t.type === "url" ? "URL the user must reach" : "Text that must appear"}</span>
                              <input value={t.value} onChange={e => setTask(i, { value: e.target.value })}
                                placeholder={t.type === "url" ? "/student/submitted" : t.type === "text" ? "was submitted" : '{"query_id": "submission", "params": {}}'} /></label>
                          )}
                          <label className={css.field} style={{ maxWidth: 160 }}><span>Max steps (5 to 35)</span>
                            <input type="number" min={5} max={35} value={t.max_steps} onChange={e => setTask(i, { max_steps: Number(e.target.value) })} /></label>
                          {t.type !== "judge" && (
                            <div className={css.toolbar} style={{ marginTop: 0 }}>
                              <button type="button" className="secondary" onClick={() => testOutcome(t)} disabled={!t.value.trim() || !!bad || probe === "running" || !dash.up}>
                                {probe === "running" ? "Testing…" : "Test this check on the live site"}
                              </button>
                            </div>
                          )}
                          {bad && <p className="hint" role="alert" style={{ margin: 0 }}>Check JSON {bad}.</p>}
                          {done && (
                            <div className={`${css.result} ${done.ok ? css.ok : css.bad}`} role="status">
                              <span className={`${css.chip} ${done.ok ? css.ok : css.warn}`}>{done.ok ? "Valid" : done.status.replace(/_/g, " ")}</span>
                              <span>{done.message}</span>
                            </div>
                          )}
                        </>
                      )}
                    </div>
                  );
                })}
              </div>
              <div className={css.toolbar}>
                <button type="button" className="secondary" onClick={addBlank}>+ Add my own task</button>
              </div>
              {!tasksValid && tasks.length > 0 && <p className="hint">Every task needs a description and a success check.</p>}
            </section>
          )}

          {/* STEP 3: launch */}
          {step === 3 && dash && (
            <section className="panel">
              <div className={css.head}><h2>Confirm and launch</h2></div>
              <p className={css.lede}>{mode === "pair" ? "For every role we test two kinds of user, the pair the study compares." : "Each person you described is tested three ways: a plain AI with no limits, an AI told to act like them, and an AI that is truly limited like them. That shows how much the limits matter."} Confirm they fairly describe who you mean, then launch. Tasks and personas are saved, the run starts, and you land on your site\u2019s dashboard to watch it.</p>
              <div className={css.grid}>
                {mode === "described" && describedList.map(d => (
                  <div key={d.persona.persona_id} className={css.card}>
                    <div className={css.cardHead}><span className={css.avatar} aria-hidden="true">{d.persona.role[0]}</span><h3 style={{ margin: 0 }}>{d.persona.role}</h3></div>
                    <div className={css.chips}>
                      <span className={`${css.chip} ${css.gold}`}>Reading: {d.persona.literacy}</span>
                      <span className={`${css.chip} ${css.gold}`}>Digital skill: {d.persona.digital_skill}</span>
                    </div>
                    <p className={css.explain} style={{ minHeight: 0 }}>{d.persona.narrative}</p>
                  </div>
                ))}
                {mode === "pair" && (["low", "high"] as const).map(level => (
                  <div key={level} className={css.card}>
                    <div className={css.cardHead}>
                      <span className={css.avatar} aria-hidden="true">{level === "low" ? "L" : "H"}</span>
                      <h3 style={{ margin: 0 }}>{level === "low" ? "Low literacy and digital skill" : "High literacy and digital skill"}</h3>
                    </div>
                    <p className={css.explain}>{PERSONA_INFO[level]}</p>
                    <div className={css.chips}>{roleNames.map(r => <span key={r} className={`${css.chip} ${css.gold}`}>{r}</span>)}</div>
                  </div>
                ))}
              </div>
              <label className="inline" style={{ marginTop: 16 }}>
                <input type="checkbox" checked={confirmed} onChange={e => setConfirmed(e.target.checked)} />
                These personas fairly describe the users I mean for {roleNames.join(" and ")}.
              </label>
              <div className={css.card} style={{ marginTop: 16 }}>
                <h3 style={{ margin: 0 }}>Ready check</h3>
                <div className={css.chips}>
                  <span className={`${css.chip} ${dash.up ? css.ok : css.bad}`}>{dash.up ? "Site is running" : "Site is not running: start it"}</span>
                  <span className={`${css.chip} ${dash.can_reset ? css.ok : css.bad}`}>{dash.reset_mode === "none" ? "Fresh browser each run" : "Data reset configured"}</span>
                  <span className={`${css.chip} ${tasksValid ? css.ok : css.bad}`}>{tasks.length} task{tasks.length === 1 ? "" : "s"}{tasksByRole.length ? ` (${tasksByRole.map(([r, n]) => `${r} ${n}`).join(", ")})` : ""}</span>
                  <span className={`${css.chip} ${confirmed ? css.ok : css.warn}`}>{confirmed ? "Personas confirmed" : "Personas not confirmed"}</span>
                </div>
                <p className={css.explain} style={{ minHeight: 0 }}>Each run logs in as the role and lets the persona agent try the task through the Persona Engine. Every step is recorded with a screenshot. Up to 30 runs, capped by a spend limit.</p>
              </div>
              {!dash.up && (
                <p role="alert" className="hint" style={{ marginTop: 12 }}>
                  <strong>{dash.label} is not running.</strong> Start it the way you normally do, then{" "}
                  <button type="button" className="secondary" onClick={() => reload(selected)}>check again</button>. You can launch once it is running.
                </p>
              )}
              <div className={css.toolbar}>
                <button type="button" onClick={launch} disabled={!canLaunch}>{launching ? "Saving and starting…" : eid ? "Launched" : "Save and launch →"}</button>
              </div>
              {launchErr && <p role="alert">{launchErr}</p>}
              {eid && (
                <div className={css.card} style={{ marginTop: 16 }} aria-live="polite">
                  <h3 style={{ margin: 0 }}>Run in progress</h3>
                  <p style={{ margin: 0 }}><span className="mono">{eid.id}</span> · status {status?.status ?? "starting"} · {finished}/{total || "?"} runs finished · cost ${(status?.cost_so_far ?? 0).toFixed(4)}</p>
                  {total > 0 && <progress value={finished} max={total} style={{ width: "100%" }} />}
                  <div className={css.toolbar} style={{ marginTop: 0 }}>
                    <a href="/runs" className="btn gold">Runs →</a>
                    <a href="/results" className="btn secondary">Results →</a>
                    <a href="/review" className="btn secondary">Review →</a>
                  </div>
                </div>
              )}
            </section>
          )}

          <div className={css.actions}>
            <button type="button" className="secondary" onClick={() => setStep(s => Math.max(0, s - 1))} disabled={step === 0}>← Back</button>
            <div style={{ display: "flex", gap: 10, alignItems: "center" }}>
              {step < 3 && !stepReady && <span className="hint" style={{ margin: 0 }}>{step === 0 ? "Pick a site that is set up to run." : step === 1 ? "Answer every question for each kind of user." : "Add at least one complete task."}</span>}
              {step < 3 && <button type="button" onClick={() => setStep(s => s + 1)} disabled={!stepReady || (step === 0 && registering)}>Continue →</button>}
            </div>
          </div>
        </div>

        <aside className={css.rail} aria-label="Setup summary">
          <h3>Mission</h3>
          <div className={css.name}>{dash?.label ?? (registering ? "New site" : "No site yet")}</div>
          
          <ul className={css.check}>
            <li className={dash?.up ? css.ok : ""}><span className={css.tick}>{dash?.up ? "✓" : ""}</span>{dash ? (dash.up ? "Site running" : "Site not running") : "No site chosen"}</li>
            <li className={dash?.can_reset ? css.ok : ""}><span className={css.tick}>{dash?.can_reset ? "✓" : ""}</span>{roleNames.length} role{roleNames.length === 1 ? "" : "s"}, {dash?.can_reset ? "reset set" : "reset needed"}</li>
            <li className={tasksValid ? css.ok : ""}><span className={css.tick}>{tasksValid ? "✓" : ""}</span>{tasks.length} task{tasks.length === 1 ? "" : "s"} ready</li>
            <li className={confirmed ? css.ok : ""}><span className={css.tick}>{confirmed ? "✓" : ""}</span>Personas {confirmed ? "confirmed" : "to confirm"}</li>
            <li className={eid ? css.ok : ""}><span className={css.tick}>{eid ? "✓" : ""}</span>{eid ? "Run launched" : "Not launched"}</li>
          </ul>
          <p className={css.note}>Persona limits come from the frozen Persona Engine configuration <code>primary-v1</code>. Parameters are experimental starting values, not facts about real people.</p>
        </aside>
      </div>
    </>
  );
}
