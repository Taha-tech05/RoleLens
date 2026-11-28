import type {
  Appointment,
  BookingInput,
  PatientRecord,
  User,
} from './types';

export const users: User[] = [
  {
    id: 'pat-001',
    name: 'Sara Ahmed',
    email: 'sara@example.com',
    password: 'patient123',
    role: 'patient',
  },
  {
    id: 'pat-002',
    name: 'Omar Khalid',
    email: 'omar@example.com',
    password: 'patient123',
    role: 'patient',
  },
  {
    id: 'doc-001',
    name: 'Dr. Lina Haddad',
    email: 'lina@clinic.example',
    password: 'doctor123',
    role: 'doctor',
  },
  {
    id: 'doc-002',
    name: 'Dr. Yusuf Mansour',
    email: 'yusuf@clinic.example',
    password: 'doctor123',
    role: 'doctor',
  },
];

export const records: PatientRecord[] = [
  {
    id: 'rec-1001',
    patientId: 'pat-001',
    date: '2026-10-14',
    type: 'Annual physical',
    diagnosis: 'General health within normal range',
    doctor: 'Dr. Lina Haddad',
    status: 'completed',
    notes: 'Advised routine blood work next quarter.',
  },
  {
    id: 'rec-1002',
    patientId: 'pat-001',
    date: '2026-08-02',
    type: 'Dermatology consult',
    diagnosis: 'Contact dermatitis',
    doctor: 'Dr. Yusuf Mansour',
    status: 'completed',
    notes: 'Topical cream prescribed for two weeks.',
  },
  {
    id: 'rec-1003',
    patientId: 'pat-001',
    date: '2026-11-05',
    type: 'Lab results review',
    diagnosis: 'Mild vitamin D deficiency',
    doctor: 'Dr. Lina Haddad',
    status: 'pending',
    notes: 'Supplement plan to be confirmed.',
  },
  {
    id: 'rec-1004',
    patientId: 'pat-002',
    date: '2026-09-19',
    type: 'Cardiology follow-up',
    diagnosis: 'Stable blood pressure',
    doctor: 'Dr. Yusuf Mansour',
    status: 'completed',
    notes: 'Continue current medication.',
  },
  {
    id: 'rec-1005',
    patientId: 'pat-002',
    date: '2026-11-11',
    type: 'Allergy assessment',
    diagnosis: 'Seasonal allergic rhinitis',
    doctor: 'Dr. Lina Haddad',
    status: 'cancelled',
    notes: 'Patient rescheduled to next month.',
  },
];

const seedAppointments: Appointment[] = [
  {
    id: 'apt-2001',
    patientId: 'pat-001',
    doctorId: 'doc-001',
    date: '2026-12-03',
    time: '09:30',
    reason: 'Follow-up on lab results',
    status: 'scheduled',
  },
  {
    id: 'apt-2002',
    patientId: 'pat-002',
    doctorId: 'doc-002',
    date: '2026-12-08',
    time: '14:00',
    reason: 'Blood pressure check',
    status: 'scheduled',
  },
  {
    id: 'apt-2003',
    patientId: 'pat-001',
    doctorId: 'doc-002',
    date: '2026-10-14',
    time: '11:00',
    reason: 'Annual physical',
    status: 'completed',
  },
];

type ClinicStore = { appointments: Appointment[] };

const globalStore = globalThis as typeof globalThis & {
  __clinicStore?: ClinicStore;
};

if (!globalStore.__clinicStore) {
  globalStore.__clinicStore = {
    appointments: seedAppointments.map((appointment) => ({ ...appointment })),
  };
}

export function getAppointments(): Appointment[] {
  return globalStore.__clinicStore!.appointments;
}

export function resetClinicStore(): void {
  globalStore.__clinicStore!.appointments = seedAppointments.map((appointment) => ({ ...appointment }));
}

export function getUserById(id: string): User | undefined {
  return users.find((user) => user.id === id);
}

export function getPatients(): User[] {
  return users.filter((user) => user.role === 'patient');
}

export function getDoctors(): User[] {
  return users.filter((user) => user.role === 'doctor');
}

export function getPatientById(id: string): User | undefined {
  return users.find((user) => user.id === id && user.role === 'patient');
}

export function getDoctorById(id: string): User | undefined {
  return users.find((user) => user.id === id && user.role === 'doctor');
}

export function getRecordsForPatient(patientId: string): PatientRecord[] {
  return records.filter((record) => record.patientId === patientId);
}

export function getRecordsForDoctor(doctorId: string): PatientRecord[] {
  const doctor = getDoctorById(doctorId);
  if (!doctor) return [];
  return records.filter((record) => record.doctor === doctor.name);
}

export function getAppointmentsForPatient(patientId: string): Appointment[] {
  return getAppointments().filter(
    (appointment) => appointment.patientId === patientId,
  );
}

export function getAppointmentsForDoctor(doctorId: string): Appointment[] {
  return getAppointments().filter(
    (appointment) => appointment.doctorId === doctorId,
  );
}

export function addAppointment(input: BookingInput): Appointment {
  const appointment: Appointment = {
    id: `apt-${Date.now()}`,
    status: 'scheduled',
    ...input,
  };
  getAppointments().push(appointment);
  return appointment;
}
