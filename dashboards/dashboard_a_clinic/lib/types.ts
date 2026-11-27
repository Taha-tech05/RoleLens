export type Role = 'patient' | 'doctor';

export interface User {
  id: string;
  name: string;
  email: string;
  password: string;
  role: Role;
}

export type RecordStatus = 'completed' | 'pending' | 'cancelled';

export interface PatientRecord {
  id: string;
  patientId: string;
  date: string;
  type: string;
  diagnosis: string;
  doctor: string;
  status: RecordStatus;
  notes: string;
}

export type AppointmentStatus = 'scheduled' | 'completed' | 'cancelled';

export interface Appointment {
  id: string;
  patientId: string;
  doctorId: string;
  date: string;
  time: string;
  reason: string;
  status: AppointmentStatus;
}

export interface BookingInput {
  patientId: string;
  doctorId: string;
  date: string;
  time: string;
  reason: string;
}

export interface Session {
  userId: string;
  role: Role;
  name: string;
}
