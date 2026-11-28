import { comparison } from "@/lib/mock";
import type { Finding } from "@/lib/types";

function List({ title, items }: { title: string; items: Finding[] }) {
  return (
    <section className="panel">
      <h2>{title} ({items.length})</h2>
      {items.length === 0 ? <p>None.</p> : (
        <ul>{items.map(f => <li key={f.fingerprint}><b>{f.issue_type}</b> on {f.page} <span className="mono">{f.element}</span></li>)}</ul>
      )}
    </section>
  );
}

export default function Compare() {
  const { before, after } = comparison.task_success;
  const delta = Math.round((after - before) * 100);
  return (
    <>
      <h1>Before / after</h1>
      <p className="hint">Sample data: this page switches to real runs once the run-diff API (T8) is available.</p>
      <p>Run {comparison.before_run} compared with {comparison.after_run}. Issues are matched by fingerprint (role, task, page, element, issue type).</p>
      <p className="big">Task success {Math.round(before * 100)}% → {Math.round(after * 100)}% ({delta >= 0 ? "+" : ""}{delta} points)</p>
      <List title="Resolved" items={comparison.resolved} />
      <List title="Still present" items={comparison.still_present} />
      <List title="New" items={comparison.new} />
    </>
  );
}
