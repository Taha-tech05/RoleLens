import { NextResponse } from 'next/server';
import { addAppointment, getDoctorById, getPatientById } from '@/lib/data';

export const runtime = 'nodejs';

function isValidDateString(value: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const parsed = new Date(`${value}T00:00:00Z`);
  if (Number.isNaN(parsed.getTime())) return false;
  return parsed.toISOString().slice(0, 10) === value;
}

export async function POST(request: Request) {
  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return NextResponse.json({ error: 'Invalid JSON body.' }, { status: 400 });
  }

  if (typeof body !== 'object' || body === null) {
    return NextResponse.json({ error: 'Invalid request body.' }, { status: 400 });
  }

  const { patientId, doctorId, date, time, reason } = body as Record<string, unknown>;

  if (
    typeof patientId !== 'string' ||
    !patientId.trim() ||
    typeof doctorId !== 'string' ||
    !doctorId.trim() ||
    typeof date !== 'string' ||
    !date.trim() ||
    typeof time !== 'string' ||
    !time.trim() ||
    typeof reason !== 'string' ||
    !reason.trim()
  ) {
    return NextResponse.json({ error: 'All fields are required.' }, { status: 400 });
  }

  const patient = getPatientById(patientId);
  if (!patient || patient.role !== 'patient') {
    return NextResponse.json({ error: 'Patient not found.' }, { status: 400 });
  }

  const doctor = getDoctorById(doctorId);
  if (!doctor || doctor.role !== 'doctor') {
    return NextResponse.json({ error: 'Doctor not found.' }, { status: 400 });
  }

  if (!isValidDateString(date)) {
    return NextResponse.json({ error: 'Please provide a valid date.' }, { status: 400 });
  }

  const today = new Date().toISOString().slice(0, 10);
  if (date < today) {
    return NextResponse.json({ error: 'Date cannot be in the past.' }, { status: 400 });
  }

  const appointment = addAppointment({
    patientId,
    doctorId,
    date,
    time,
    reason: reason.trim(),
  });

  return NextResponse.json({ appointment }, { status: 201 });
}
