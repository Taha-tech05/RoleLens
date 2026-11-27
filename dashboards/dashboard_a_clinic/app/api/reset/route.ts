import { NextResponse } from 'next/server';
import { getAppointments, resetClinicStore } from '@/lib/data';

export const runtime = 'nodejs';

export async function POST() {
  resetClinicStore();
  return NextResponse.json({ ok: true, appointments: getAppointments().length });
}
