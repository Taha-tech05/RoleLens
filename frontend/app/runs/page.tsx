import { API, api } from "@/lib/api";
import type { Run } from "@/lib/types";

export const dynamic = "force-dynamic";

const label = (r: Run) => (r.status !== "completed" ? r.status : r.abandoned ? "abandoned" : r.success ? "success" : "failure");

export default async function Runs() {
  let runs: Run[];
  try {
    runs = await api<Run[]>("/runs");
  } catch (e) {
    return <><h1>Runs</h1><p role="alert">Could not load runs from {API}: {String(e)}</p></>;
  }
  const cost = runs.reduce((s, r) => s + (r.total_cost ?? 0), 0);
  return (
    <>
      <h1>Runs</h1>
      <p>{runs.filter(r => ["completed", "failed"].includes(r.status)).length} of {runs.length} finished · cost so far ${cost.toFixed(2)}</p>
      {runs.length === 0 ? <p>No runs yet. Start an experiment from the backend.</p> : (
        <table>
          <thead><tr><th>Run</th><th>Dashboard</th><th>Role</th><th>Task</th><th>Condition</th><th>Level</th><th>Status</th><th>Steps</th><th>Cost</th></tr></thead>
          <tbody>
            {runs.map(r => (
              <tr key={r.run_id}>
                <td>{r.run_id}</td><td>{r.dashboard}</td><td>{r.role}</td><td>{r.task_id}</td><td>{r.condition}</td>
                <td>{r.literacy_level ?? "-"}</td>
                <td><span className={`status ${label(r)}`}>{label(r)}</span></td>
                <td>{r.total_steps ?? "-"}</td>
                <td>${(r.total_cost ?? 0).toFixed(2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
