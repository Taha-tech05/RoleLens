import { redirect } from 'next/navigation';
import { requireRole } from '@/lib/auth';
import { getRecordsForPatient } from '@/lib/data';
import RecordsTable from './RecordsTable';

export default function PatientRecordsPage() {
  const session = requireRole('patient');
  if (!session) {
    redirect('/login');
  }

  const patientRecords = getRecordsForPatient(session.userId);

  return (
    <>
      <div className="topbar">
        <div>
          <h1>Medical Records</h1>
          <p>Your full visit history and clinical notes.</p>
        </div>
      </div>
      <div className="content">
        <div className="card">
          <h2 className="card-title">Medical Records</h2>
          <p className="card-subtitle">
            {patientRecords.length} record{patientRecords.length === 1 ? '' : 's'} on file.
          </p>
          <RecordsTable records={patientRecords} />
        </div>
      </div>
    </>
  );
}
