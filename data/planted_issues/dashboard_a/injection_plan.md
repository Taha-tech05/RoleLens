# Dashboard A — Injection Plan (T2a follow-up)

**PRIVATE — blinded from Ali until Persona Engine parameters are frozen. Reviewer: Hasan.**

This plan describes how each planted issue in `planted_issues.json` will be introduced
into Dashboard A **in a later task (T2a)**. This dataset task does **not** modify any UI
code: Dashboard A (T1) currently ships a clean baseline, and every `clean_screens.json`
entry is the matched negative (same screen/element, no defect) used to measure false
positives.

For each row: introduce the defect in `target_component`, and preserve the matched clean
control (`clean_counterpart_id`) as the correct implementation. Paths are relative to the
worktree root.

| issue_id | role | page | type / flag | target_component | How to introduce the defect | Matched clean control |
|---|---|---|---|---|---|---|
| DA-P-001 | patient | /patient/records | medical_jargon / MEDICAL_JARGON | dashboards/dashboard_a_clinic/app/patient/records/RecordsTable.tsx | Render `record.diagnosis` through a clinical-shorthand map (e.g. `Contact dermatitis` → `Dermatitis contact (L23.9)`). | DA-C-001: show the plain-language diagnosis string unchanged. |
| DA-P-002 | patient | /patient | medical_jargon / MEDICAL_JARGON | dashboards/dashboard_a_clinic/app/patient/page.tsx | Change the first stat-card label from `Total records` to `EMR entries`. | DA-C-002: keep the label `Total records`. |
| DA-P-003 | patient | /patient/records | icon_only_button / ICON_ONLY_BUTTON | dashboards/dashboard_a_clinic/app/patient/records/RecordsTable.tsx | Add a toolbar `<button>` with only an SVG icon, `aria-label` removed and no text. | DA-C-003: render a visible-text `Print records` button with an accessible name. |
| DA-P-004 | patient | /patient | hidden_menu / HIDDEN_CONTROL | dashboards/dashboard_a_clinic/components/Sidebar.tsx | Wrap `<nav>` links in a collapsed panel toggled by a hamburger that starts `display:none` (or `visibility:hidden`). | DA-C-004: render all patient nav links visible by default. |
| DA-P-005 | patient | /patient | hover_only_menu / HOVER_ONLY_MENU | dashboards/dashboard_a_clinic/components/Sidebar.tsx | Move the sign-out/user controls into a menu shown only via CSS `:hover` on the footer, with no click/focus handler. | DA-C-005: keep sign-out always visible and click/keyboard operable. |
| DA-P-006 | patient | /patient/book | dead_button / DEAD_CONTROL | dashboards/dashboard_a_clinic/app/patient/book/BookingForm.tsx | Change the submit button to `type="button"` and remove `onSubmit`/handler so clicking performs no request. | DA-C-006: keep `onSubmit` → `POST /api/bookings` and success handling. |
| DA-P-007 | patient | /patient/book | broken_flow / BROKEN_FLOW | dashboards/dashboard_a_clinic/app/patient/book/BookingForm.tsx | Point the back link `href` to a non-existent route (e.g. `/patient/dashboard`). | DA-C-007: keep `href="/patient"`. |
| DA-P-008 | patient | /patient/book | ambiguous_label / AMBIGUOUS_LABEL | dashboards/dashboard_a_clinic/app/patient/book/BookingForm.tsx | Change the reason `<label>` text to `Info` and remove placeholder/hint. | DA-C-008: keep label `Reason for visit` plus a helpful hint. |
| DA-P-009 | patient | /patient/book | missing_feedback / MISSING_FEEDBACK | dashboards/dashboard_a_clinic/app/patient/book/BookingForm.tsx | Remove the `{error ? ...}` and `{success ? ...}` message blocks and clear the form after submit. | DA-C-009: keep inline success and error messages. |
| DA-P-010 | patient | /patient/records | inconsistent_navigation / INCONSISTENT_NAV | dashboards/dashboard_a_clinic/app/patient/layout.tsx | On this page only, relabel the records link `Records` and reorder links relative to the overview. | DA-C-010: keep `Medical Records` label and fixed link order everywhere. |
| DA-P-011 | patient | /patient/records | dead_button / DEAD_CONTROL | dashboards/dashboard_a_clinic/app/patient/records/RecordsTable.tsx | Add an `Export records` button with no `onClick`/handler. | DA-C-011: wire export or hide/disable it with a tooltip. |
| DA-P-012 | patient | /patient | ambiguous_label / AMBIGUOUS_LABEL | dashboards/dashboard_a_clinic/app/patient/page.tsx | Add a bare `View` link on each recent-record row with no context. | DA-C-012: use `View record details` descriptive text. |
| DA-P-013 | patient | /patient | missing_feedback / MISSING_FEEDBACK | dashboards/dashboard_a_clinic/app/patient/page.tsx | Do not include newly created appointments in `upcomingAppointments` and show no confirmation banner. | DA-C-013: include new appointments and show a confirmation banner. |
| DA-P-014 | patient | /patient/book | icon_only_button / ICON_ONLY_BUTTON | dashboards/dashboard_a_clinic/app/patient/book/BookingForm.tsx | Replace the labeled date `<input type="date">` with an icon-only calendar control lacking a visible/accessible label. | DA-C-014: keep the labeled `Date` native date input. |
| DA-P-015 | patient | /login | inconsistent_navigation / INCONSISTENT_NAV | dashboards/dashboard_a_clinic/app/login/page.tsx | Change the brand text to `Dashboard A` and remove the `Clinic Portal` identity used elsewhere. | DA-C-015: keep `Clinic Portal` branding and `Sign in` heading. |
| DA-P-016 | doctor | /doctor/appointments | medical_jargon / MEDICAL_JARGON | dashboards/dashboard_a_clinic/app/doctor/appointments/page.tsx | Map `appointment.reason` through clinical abbreviations (e.g. `Follow-up on lab results` → `F/U labs`). | DA-C-016: render the plain-language reason. |
| DA-P-017 | doctor | /doctor/patients | medical_jargon / MEDICAL_JARGON | dashboards/dashboard_a_clinic/app/doctor/patients/PatientTable.tsx | Change the header `Last Visit` to `LOR`. | DA-C-017: keep header `Last Visit`. |
| DA-P-018 | doctor | /doctor/patients | icon_only_button / ICON_ONLY_BUTTON | dashboards/dashboard_a_clinic/app/doctor/patients/PatientTable.tsx | Add an icon-only row action button with no text and no `aria-label`. | DA-C-018: render a labeled `Open` action. |
| DA-P-019 | doctor | /doctor | hidden_menu / HIDDEN_CONTROL | dashboards/dashboard_a_clinic/components/Sidebar.tsx | Collapse the doctor nav behind a hidden hamburger panel (same mechanism as DA-P-004). | DA-C-019: keep doctor nav links visible by default. |
| DA-P-020 | doctor | /doctor/appointments | hover_only_menu / HOVER_ONLY_MENU | dashboards/dashboard_a_clinic/app/doctor/appointments/page.tsx | Add per-row actions revealed only via CSS `:hover` on the row, with no focus/click support. | DA-C-020: make row actions available on focus and click. |
| DA-P-021 | doctor | /doctor/appointments | dead_button / DEAD_CONTROL | dashboards/dashboard_a_clinic/app/doctor/appointments/page.tsx | Add a `Mark complete` button per row with no handler. | DA-C-021: wire it to update appointment status with feedback. |
| DA-P-022 | doctor | /doctor/patients | broken_flow / BROKEN_FLOW | dashboards/dashboard_a_clinic/app/doctor/patients/PatientTable.tsx | Make each patient name link to `/doctor/patients/<id>` although no such route exists. | DA-C-022: link to a real detail route or render rows non-interactive. |
| DA-P-023 | doctor | /doctor | ambiguous_label / AMBIGUOUS_LABEL | dashboards/dashboard_a_clinic/app/doctor/page.tsx | Shorten the stat-card label `Scheduled appointments` to `Apts`. | DA-C-023: keep `Scheduled appointments`. |
| DA-P-024 | doctor | /doctor/appointments | missing_feedback / MISSING_FEEDBACK | dashboards/dashboard_a_clinic/app/doctor/appointments/page.tsx | After an action, do not update the table or show a toast/error region. | DA-C-024: update the row and show a confirmation or error. |
| DA-P-025 | doctor | /doctor/patients | inconsistent_navigation / INCONSISTENT_NAV | dashboards/dashboard_a_clinic/app/doctor/layout.tsx | Reorder/relabel doctor sidebar links on this page only. | DA-C-025: keep identical labels and order across doctor pages. |
| DA-P-026 | doctor | /doctor | dead_button / DEAD_CONTROL | dashboards/dashboard_a_clinic/app/doctor/page.tsx | Add a `View all` button on the Upcoming Appointments card with no handler. | DA-C-026: wire it to navigate to `/doctor/appointments`. |
| DA-P-027 | doctor | /doctor/patients | ambiguous_label / AMBIGUOUS_LABEL | dashboards/dashboard_a_clinic/app/doctor/patients/PatientTable.tsx | Change the `Records` header to `Records` without clarifying it is a count (or to `Recs`). | DA-C-027: keep header `Record count`. |
| DA-P-028 | doctor | /doctor/patients | missing_feedback / MISSING_FEEDBACK | dashboards/dashboard_a_clinic/app/doctor/patients/PatientTable.tsx | Remove the `patients.length === 0` empty-state branch so an empty roster renders blank. | DA-C-028: keep the `No patients found.` empty state. |
| DA-P-029 | doctor | /doctor/appointments | icon_only_button / ICON_ONLY_BUTTON | dashboards/dashboard_a_clinic/app/doctor/appointments/page.tsx | Add an icon-only filter button with no text/`aria-label`. | DA-C-029: render a labeled `Filter appointments` control. |
| DA-P-030 | doctor | /doctor/appointments | inconsistent_navigation / INCONSISTENT_NAV | dashboards/dashboard_a_clinic/app/doctor/layout.tsx | Break the active-link logic so Appointments is not highlighted (or the wrong link is) and diverge the breadcrumb. | DA-C-030: keep correct active state and consistent breadcrumb/heading. |

## Notes

- Every planted issue has exactly one matched clean control (see `clean_counterpart_id`).
- Injecting a defect must not touch the matched clean control; the clean control is the
  same element in its correct form, used as a negative to measure false positives.
- Do not introduce the defect in a way that also changes the element's page/route; the
  validator enforces that clean and issue share a page.
- T2a will apply these injections on a separate branch and re-run the validator plus the
  experiment runner. This dataset task only produces the labels and plan.
