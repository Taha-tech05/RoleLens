import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { createElement, type ReactElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { afterEach, describe, expect, it, vi } from 'vitest';
import DoctorOverviewPage from '@/app/doctor/page';
import DoctorPatientsPage from '@/app/doctor/patients/page';
import PatientOverviewPage from '@/app/patient/page';
import PatientRecordsPage from '@/app/patient/records/page';
import { GET } from '@/app/api/state/route';
import { addAppointment, resetClinicStore } from '@/lib/data';

vi.mock('@/lib/auth', () => ({
  requireRole: (role: string) =>
    role === 'patient'
      ? { userId: 'pat-001', role, name: 'Sara Ahmed' }
      : { userId: 'doc-001', role, name: 'Dr. Lina Haddad' },
}));

interface TextTask {
  task_id: string;
  role: 'patient' | 'doctor';
  expected_outcome: { type: string; value: string | { text: string; regex?: boolean } };
}

const tasksPath = fileURLToPath(
  new URL('../../../data/planted_issues/dashboard_a/tasks.json', import.meta.url),
);
const textTasks = (JSON.parse(readFileSync(tasksPath, 'utf-8')) as TextTask[]).filter(
  (task) => task.expected_outcome.type === 'text',
);

const START_PAGE = { patient: PatientOverviewPage, doctor: DoctorOverviewPage };
const ANSWER_PAGE: Record<string, () => ReactElement> = {
  'DA-PAT-02': PatientRecordsPage,
  'DA-PAT-03': PatientRecordsPage,
  'DA-DOC-02': DoctorPatientsPage,
  'DA-DOC-03': DoctorPatientsPage,
};

function visibleText(Page: () => ReactElement): string {
  return renderToStaticMarkup(createElement(Page)).replace(/<[^>]+>/g, ' ');
}

function matches(task: TextTask, text: string): boolean {
  const value = task.expected_outcome.value;
  const spec = typeof value === 'string' ? { text: value, regex: false } : value;
  return spec.regex
    ? new RegExp(spec.text, 'i').test(text)
    : text.toLowerCase().includes(spec.text.toLowerCase());
}

describe('text-outcome tasks', () => {
  it('covers every text task', () => {
    expect(textTasks.map((task) => task.task_id).sort()).toEqual(Object.keys(ANSWER_PAGE).sort());
  });

  it.each(textTasks)('$task_id is not already satisfied on the start page', (task) => {
    expect(matches(task, visibleText(START_PAGE[task.role]))).toBe(false);
  });

  it.each(textTasks)('$task_id is satisfied on the page that answers it', (task) => {
    expect(matches(task, visibleText(ANSWER_PAGE[task.task_id]))).toBe(true);
  });
});

describe('GET /api/state', () => {
  afterEach(() => resetClinicStore());

  it('reflects the live store and exposes no credentials', async () => {
    const before = await (await GET()).json();
    addAppointment({
      patientId: 'pat-001',
      doctorId: 'doc-002',
      date: '2030-01-15',
      time: '10:00',
      reason: 'State export test',
    });
    const after = await (await GET()).json();

    expect(after.appointments).toHaveLength(before.appointments.length + 1);
    expect(after.appointments.at(-1)).toMatchObject({ patient_id: 'pat-001', doctor_id: 'doc-002' });
    expect(JSON.stringify(after)).not.toMatch(/password|@example|@clinic/i);
  });
});
