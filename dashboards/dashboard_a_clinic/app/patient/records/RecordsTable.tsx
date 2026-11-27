import type { PatientRecord } from '@/lib/types';

export default function RecordsTable({ records }: { records: PatientRecord[] }) {
  if (records.length === 0) {
    return <div className="empty">No records found.</div>;
  }

  return (
    <div className="table-wrap">
      <table className="table">
        <thead>
          <tr>
            <th>Date</th>
            <th>Type</th>
            <th>Diagnosis</th>
            <th>Doctor</th>
            <th>Status</th>
            <th>Notes</th>
          </tr>
        </thead>
        <tbody>
          {records.map((record) => (
            <tr key={record.id}>
              <td>{record.date}</td>
              <td>{record.type}</td>
              <td>{record.diagnosis}</td>
              <td>{record.doctor}</td>
              <td>
                <span className={`badge badge-${record.status}`}>{record.status}</span>
              </td>
              <td>{record.notes}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
