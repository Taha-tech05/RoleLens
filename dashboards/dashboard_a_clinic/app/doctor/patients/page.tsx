import { redirect } from 'next/navigation';
import PatientTable from './PatientTable';
import { requireRole } from '@/lib/auth';
import { getPatients } from '@/lib/data';

export default function DoctorPatientsPage() {
  const session = requireRole('doctor');
  if (!session) {
    redirect('/login');
  }

  return (
    <>
      <div className="topbar">
        <div>
          <h1>Patients</h1>
          <p>Everyone registered at the clinic.</p>
        </div>
      </div>
      <div className="content">
        <div className="card">
          <h2 className="card-title">Patients</h2>
          <p className="card-subtitle">
            Patient roster with record counts and latest visit.
          </p>
          <PatientTable patients={getPatients()} />
        </div>
      </div>
    </>
  );
}
