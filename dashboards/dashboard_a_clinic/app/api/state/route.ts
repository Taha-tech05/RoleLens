import { NextResponse } from 'next/server';
import { getAppointments, records } from '@/lib/data';

export const runtime = 'nodejs';
// Must reflect the live in-memory store, never a response cached at build time.
export const dynamic = 'force-dynamic';

/**
 * Test-only, read-only export of the synthetic data so the RoleLens outcome checker can verify end state.
 * It contains no accounts or passwords. The app does not link to it.
 */
export async function GET() {
  return NextResponse.json({
    appointments: getAppointments().map((a) => ({
      id: a.id,
      patient_id: a.patientId,
      doctor_id: a.doctorId,
      date: a.date,
      time: a.time,
      reason: a.reason,
      status: a.status,
    })),
    records: records.map((r) => ({
      id: r.id,
      patient_id: r.patientId,
      date: r.date,
      type: r.type,
      diagnosis: r.diagnosis,
      status: r.status,
    })),
  });
}
