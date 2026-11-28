// shortcut: sample before/after data for the compare page; replace with the run-diff API once T8's route exists.
import type { Finding } from "./types";

const sample = (id: string, issue_type: string, page: string, element: string): Finding => ({
  finding_id: id, run_id: null, source: "agent", category: "usability", severity: "high", role: "student",
  task_id: "T1", page, element, evidence: null, fingerprint: id, trace_step_number: null, issue_type,
});

export const comparison = {
  before_run: "r-101", after_run: "r-201",
  resolved: [sample("fp-1", "icon_only", "/student/assignments", "#submit")],
  still_present: [sample("fp-2", "jargon", "/student/grades", "th:nth-of-type(4)")],
  new: [] as Finding[],
  task_success: { before: 0.4, after: 0.8 },
};
