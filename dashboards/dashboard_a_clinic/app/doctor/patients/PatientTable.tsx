import { getRecordsForPatient } from '@/lib/data';
import type { User } from '@/lib/types';

export default function PatientTable({ patients }: { patients: User[] }) {
  if (patients.length === 0) {
    return <div className="empty">No patients found.</div>;
  }

  const rows = patients.map((patient) => {
    const patientRecords = getRecordsForPatient(patient.id);
    const lastVisit = patientRecords.reduce<string | null>(
      (latest, record) =>
        !latest || record.date > latest ? record.date : latest,
      null,
    );
    return { patient, recordCount: patientRecords.length, lastVisit };
  });

  return (
    <div className="table-wrap">
      <table className="table">
        <thead>
          <tr>
            <th>Name</th>
            <th>Email</th>
            <th>Records</th>
            <th>Last Visit</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(({ patient, recordCount, lastVisit }) => (
            <tr key={patient.id}>
              <td>{patient.name}</td>
              <td>{patient.email}</td>
              <td>{recordCount}</td>
              <td>{lastVisit ?? <span className="muted">No records</span>}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
