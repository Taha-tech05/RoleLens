// Mirrors the Pydantic models in backend/app/schemas (task, persona, trace, finding, labels) and the
// /runs response in backend/app/api/routes/runs.py. Only the fields the pages use are listed.

export type Level = "low" | "medium" | "high";

export type ExpectedOutcome = { type: "url" | "text" | "db" | "judge"; value: string };

export type Task = {
  task_id: string;
  dashboard: string;
  role: string;
  description: string;
  expected_outcome: ExpectedOutcome;
  max_steps: number;
};

export type PersonaSpec = {
  dashboard?: string;
  role: string;
  literacy: Level;
  digital_skill: Level;
  constraints: string[];
  narrative: string;
  confirmed_by_owner: boolean;
};

export type TraceStep = {
  run_id: string;
  condition: "C1" | "C2" | "C3";
  step: number;
  action: string;
  target_id: string | null;
  screenshot_path: string | null;
  reasoning: string;
  reported_issue: string | null;
  timestamp: string;
};

export type Finding = {
  finding_id: string;
  run_id: string | null;
  source: "agent" | "ux_agent" | "axe" | "detector";
  category: "usability" | "accessibility" | "functional";
  severity: string | null; // low | medium | high | critical
  role: string | null;
  task_id: string | null;
  page: string | null;
  element: string | null;
  evidence: Record<string, unknown> | string | null;
  fingerprint: string | null;
  trace_step_number: number | null;
  issue_type: string | null;
};

export type Recommendation = { finding_id: string; change: string; rationale: string };

export type Verdict = "valid" | "false_positive" | "resolved";

export type ReviewLabel = { finding_id: string; reviewer: string; verdict: Verdict; note: string };

export type Run = {
  run_id: string;
  experiment_id: string | null;
  dashboard: string;
  role: string;
  task_id: string;
  condition: "C1" | "C2" | "C3";
  literacy_level: Level | null;
  status: string; // pending | running | completed | failed
  success: boolean | null;
  abandoned: boolean | null;
  total_steps: number | null;
  total_cost: number | null;
};
