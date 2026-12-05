import { LaunchRun } from "@/components/LaunchRun";
import { API, api } from "@/lib/api";
import type { Run } from "@/lib/types";

export const dynamic = "force-dynamic";

const label = (r: Run) => (r.status !== "completed" ? r.status : r.abandoned ? "abandoned" : r.success ? "success" : "failure");

export default async function Runs() {
  let runs: Run[];
  try {
    runs = await api<Run[]>("/runs");
  } catch (e) {
    return (
      <>
        <div className="eyebrow">Experiment Telemetry</div>
        <h1>Runs</h1>
      <LaunchRun />
        <p role="alert">Could not load runs from {API}: {String(e)}</p>
      </>
    );
  }
  const cost = runs.reduce((s, r) => s + (r.total_cost ?? 0), 0);
  const finished = runs.filter(r => ["completed", "failed"].includes(r.status)).length;
  const succeeded = runs.filter(r => r.status === "completed" && r.success && !r.abandoned).length;

  return (
    <>
      <div className="eyebrow">Experiment Telemetry</div>
      <h1>Runs</h1>
      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-label">Total Runs</div>
          <div className="kpi-value">{runs.length}</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Finished</div>
          <div className="kpi-value">{finished}</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Succeeded</div>
          <div className="kpi-value" style={{ color: "var(--emerald)" }}>{succeeded}</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Total Cost</div>
          <div className="kpi-value" style={{ color: "var(--gold-700)" }}>${cost.toFixed(2)}</div>
        </div>
      </div>

      {runs.length === 0 ? (
        <div className="panel"><p className="hint">No runs yet. Start an experiment from the backend.</p></div>
      ) : (
        <div className="table-wrap">
          <table>
            <thead>
              <tr><th>Run</th><th>Dashboard</th><th>Role</th><th>Task</th><th>Condition</th><th>Level</th><th>Status</th><th>Steps</th><th>Cost</th></tr>
            </thead>
            <tbody>
              {runs.map(r => (
                <tr key={r.run_id}>
                  <td className="mono">{r.run_id}</td>
                  <td>{r.dashboard}</td>
                  <td>{r.role}</td>
                  <td className="mono">{r.task_id}</td>
                  <td><span className="tag gold">{r.condition}</span></td>
                  <td>{r.literacy_level ?? "-"}</td>
                  <td><span className={`status ${label(r)}`}>{label(r)}</span></td>
                  <td>{r.total_steps ?? "-"}</td>
                  <td className="mono">${(r.total_cost ?? 0).toFixed(2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
