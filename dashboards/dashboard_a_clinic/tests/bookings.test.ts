import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { POST } from '@/app/api/bookings/route';
import { getAppointments } from '@/lib/data';
import type { Appointment } from '@/lib/types';

const BASE_URL = 'http://localhost:3001';
const FUTURE_DATE = '2030-01-15';

function bookingRequest(body: unknown): Request {
  return new Request(`${BASE_URL}/api/bookings`, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify(body),
  });
}

function validBody(overrides: Record<string, unknown> = {}) {
  return {
    patientId: 'pat-001',
    doctorId: 'doc-001',
    date: FUTURE_DATE,
    time: '10:00',
    reason: 'Routine check-up',
    ...overrides,
  };
}

describe('POST /api/bookings', () => {
  let snapshot: Appointment[];

  beforeEach(() => {
    snapshot = [...getAppointments()];
  });

  afterEach(() => {
    const appointments = getAppointments();
    appointments.splice(0, appointments.length, ...snapshot);
  });

  it('creates an appointment for a valid request', async () => {
    const before = getAppointments().length;
    const response = await POST(bookingRequest(validBody()));
    expect(response.status).toBe(201);

    const body = (await response.json()) as { appointment: Appointment };
    expect(body.appointment).toMatchObject({
      patientId: 'pat-001',
      doctorId: 'doc-001',
      date: FUTURE_DATE,
      time: '10:00',
      reason: 'Routine check-up',
      status: 'scheduled',
    });
    expect(body.appointment.id).toBeTruthy();
    expect(getAppointments().length).toBe(before + 1);
    expect(getAppointments()).toContainEqual(body.appointment);
  });

  it('returns 400 when a required field is missing', async () => {
    const { reason: _reason, ...withoutReason } = validBody();
    const response = await POST(bookingRequest(withoutReason));
    expect(response.status).toBe(400);
    expect(getAppointments().length).toBe(snapshot.length);
  });

  it('returns 400 when a required field is blank', async () => {
    const response = await POST(bookingRequest(validBody({ reason: '   ' })));
    expect(response.status).toBe(400);
  });

  it('returns 400 for an unknown patient', async () => {
    const response = await POST(bookingRequest(validBody({ patientId: 'pat-999' })));
    expect(response.status).toBe(400);
  });

  it('returns 400 for an unknown doctor', async () => {
    const response = await POST(bookingRequest(validBody({ doctorId: 'doc-999' })));
    expect(response.status).toBe(400);
  });

  it('returns 400 for an invalid date', async () => {
    const response = await POST(bookingRequest(validBody({ date: '2026-02-30' })));
    expect(response.status).toBe(400);
  });

  it('returns 400 for a date in the past', async () => {
    const response = await POST(bookingRequest(validBody({ date: '2000-01-01' })));
    expect(response.status).toBe(400);
  });

  it('returns 400 for an invalid JSON body', async () => {
    const request = new Request(`${BASE_URL}/api/bookings`, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: '{not valid json',
    });
    const response = await POST(request);
    expect(response.status).toBe(400);
  });
});
