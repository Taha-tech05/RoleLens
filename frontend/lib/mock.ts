// shortcut: mock data until the FastAPI endpoints exist; replace each export with a fetch to the backend.
import type { Finding, Run, TraceStep } from "./types";

export const runs: Run[] = [
  { run_id: "r-101", role: "student", task_id: "B-S1", condition: "C3", level: "low", status: "abandoned", steps: 9, max_steps: 35, cost_usd: 0.04 },
  { run_id: "r-102", role: "student", task_id: "B-S1", condition: "C3", level: "high", status: "success", steps: 7, max_steps: 35, cost_usd: 0.03 },
  { run_id: "r-103", role: "teacher", task_id: "B-T2", condition: "C2", level: "low", status: "running", steps: 4, max_steps: 35, cost_usd: 0.02 },
  { run_id: "r-104", role: "teacher", task_id: "B-T3", condition: "C1", level: "-", status: "queued", steps: 0, max_steps: 35, cost_usd: 0 },
];

export const findings: Finding[] = [
  { finding_id: "agent-1a2b", run_id: "r-101", source: "agent", category: "usability", severity: 4, role: "student",
    task_id: "B-S1", page: "/student/assignments/2/submit", element: "#next-step",
    evidence: { issue_type: "abandoned", step: 6, reported_issue: "I do not understand what 'attest originality' means." },
    fingerprint: "1a2b", recommendation: "Replace 'Attest originality' with 'I confirm this is my own work'." },
  { finding_id: "detector-3c4d", run_id: "r-101", source: "detector", category: "functional", severity: 3, role: "student",
    task_id: "", page: "/student/courses", element: "div.card:nth-of-type(2) > button",
    evidence: { issue_type: "dead_control", signals: [], attempts: 2, needs_review: true },
    fingerprint: "3c4d", recommendation: "Make 'View syllabus' open the syllabus, or remove the button." },
  { finding_id: "axe-5e6f", run_id: "r-101", source: "axe", category: "accessibility", severity: 3, role: "student",
    task_id: "", page: "/student/grades", element: "td.muted",
    evidence: { issue_type: "axe:color-contrast", rule: "color-contrast", note: "Automated check; automated tools cover only part of WCAG." },
    fingerprint: "5e6f", recommendation: "Darken the grey feedback text so it is easier to read." },
  { finding_id: "ux_agent-7a8b", run_id: "r-103", source: "ux_agent", category: "usability", severity: 2, role: "teacher",
    task_id: "B-T2", page: "/teacher/submissions", element: "table",
    evidence: { issue_type: "heuristic", heuristic: "Nielsen #6 Recognition rather than recall", chunk_id: "N6-02" },
    fingerprint: "7a8b", recommendation: "Show the assignment title next to each submission instead of only its code." },
];

export const traces: Record<string, TraceStep[]> = {
  "r-101": [
    { run_id: "r-101", condition: "C3", step: 1, action: "click", target_id: "Assignments tab", screenshot_path: null,
      reasoning: "The task is about an assignment, so I open Assignments.", reported_issue: null, timestamp: "10:00:01" },
    { run_id: "r-101", condition: "C3", step: 2, action: "click", target_id: "Submit (Functions Quiz)", screenshot_path: null,
      reasoning: "This card matches the assignment named in the task.", reported_issue: null, timestamp: "10:00:05" },
    { run_id: "r-101", condition: "C3", step: 6, action: "report_issue", target_id: "#next-step", screenshot_path: null,
      reasoning: "The checkbox text is an [unfamiliar word] and I cannot continue without it.",
      reported_issue: "I do not understand what 'attest originality' means.", timestamp: "10:00:21" },
    { run_id: "r-101", condition: "C3", step: 9, action: "give_up", target_id: null, screenshot_path: null,
      reasoning: "Too confusing: patience budget reached.", reported_issue: null, timestamp: "10:00:33" },
  ],
};

export const comparison = {
  before_run: "r-101", after_run: "r-201",
  resolved: [findings[0]], still_present: [findings[2]], new: [] as Finding[],
  task_success: { before: 0.4, after: 0.8 },
};
