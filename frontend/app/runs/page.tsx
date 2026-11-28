import { runs } from "@/lib/mock";

export default function Runs() {
  const cost = runs.reduce((s, r) => s + r.cost_usd, 0);
  return (
    <>
      <h1>Runs</h1>
      <p>{runs.filter(r => !["queued", "running"].includes(r.status)).length} of {runs.length} finished · cost so far ${cost.toFixed(2)}</p>
      <table>
        <thead><tr><th>Run</th><th>Role</th><th>Task</th><th>Condition</th><th>Level</th><th>Status</th><th>Steps</th><th>Cost</th></tr></thead>
        <tbody>
          {runs.map(r => (
            <tr key={r.run_id}>
              <td>{r.run_id}</td><td>{r.role}</td><td>{r.task_id}</td><td>{r.condition}</td><td>{r.level}</td>
              <td><span className={`status ${r.status}`}>{r.status}</span></td>
              <td><progress max={r.max_steps} value={r.steps} aria-label={`${r.steps} of ${r.max_steps} steps`} /> {r.steps}/{r.max_steps}</td>
              <td>${r.cost_usd.toFixed(2)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
