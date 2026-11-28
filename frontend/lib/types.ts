// Mirrors the shared formats in task guide 1.2. Owners: Task/PersonaSpec/Finding = Taha,
// TraceStep = Ali, ReviewLabel = Hasan. Update here when the Pydantic models are frozen.

export type Level = "low" | "medium" | "high";

export type ExpectedOutcome = { type: "url" | "text" | "db"; value: string };

export type Task = {
  task_id: string;
  dashboard: string;
  role: string;
  description: string;
  expected_outcome: ExpectedOutcome;
  max_steps: number;
};

export type PersonaSpec = {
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
  run_id: string;
  source: "agent" | "ux_agent" | "axe" | "detector";
  category: "usability" | "accessibility" | "functional";
  severity: number;
  role: string;
  task_id: string;
  page: string;
  element: string;
  evidence: Record<string, unknown>;
  fingerprint: string;
  recommendation?: string;
};

export type Verdict = "valid" | "false_positive" | "resolved";

export type ReviewLabel = { finding_id: string; reviewer: string; verdict: Verdict; note: string };

export type Run = {
  run_id: string;
  role: string;
  task_id: string;
  condition: "C1" | "C2" | "C3";
  level: Level | "-";
  status: "queued" | "running" | "success" | "failure" | "abandoned";
  steps: number;
  max_steps: number;
  cost_usd: number;
};
