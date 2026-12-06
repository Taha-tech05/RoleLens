import type { Run } from "@/lib/types";

// Plain-language names for runs, so nobody has to read run or finding ids.
export type TaskLite = { task_id: string; description: string; role?: string };

const CONDITION: Record<string, string> = { C1: "generic tester", C2: "tester told to act like the person", C3: "tester held to the person's limits" };
const LEVEL: Record<string, string> = { low: "low-skill", medium: "medium-skill", high: "high-skill" };

export type Outcome = { key: "passed" | "failed" | "gaveup" | "error" | "running"; label: string };

export function outcomeOf(r: Pick<Run, "status" | "success" | "abandoned">): Outcome {
  if (r.status === "pending" || r.status === "running") return { key: "running", label: "Still running" };
  if (r.status === "failed") return { key: "error", label: "Run error" };
  if (r.success) return { key: "passed", label: "Passed" };
  if (r.abandoned) return { key: "gaveup", label: "Gave up" };
  return { key: "failed", label: "Failed" };
}

export const outcomeIcon = (o: Outcome) => ({ passed: "✓", failed: "✗", gaveup: "⏸", error: "!", running: "…" }[o.key]);

export function taskTitle(taskId: string | null | undefined, tasks: Record<string, TaskLite>): string {
  const t = taskId ? tasks[taskId]?.description : "";
  return t ? t.replace(/\.$/, "") : taskId ?? "Unnamed task";
}

export function whoLabel(r: Pick<Run, "role" | "condition" | "literacy_level">): string {
  const level = r.literacy_level ? `${LEVEL[r.literacy_level] ?? r.literacy_level} ` : "";
  return `${level}${r.role}, ${CONDITION[r.condition] ?? r.condition}`;
}

// e.g. "✓ Passed · Submit your answer for the Functions Quiz · low-skill student, tester held to the person's limits"
export function runName(r: Run, tasks: Record<string, TaskLite>): string {
  const o = outcomeOf(r);
  return `${outcomeIcon(o)} ${o.label} · ${taskTitle(r.task_id, tasks)} · ${whoLabel(r)}`;
}
