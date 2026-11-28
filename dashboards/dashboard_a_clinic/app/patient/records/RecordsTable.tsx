import type { PatientRecord } from '@/lib/types';

interface RecordsTableProps {
  records: PatientRecord[];
  /** Overview mode: clinical details are shown only on the Medical Records page. */
  summary?: boolean;
}

export default function RecordsTable({ records, summary = false }: RecordsTableProps) {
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
            {summary ? null : <th>Diagnosis</th>}
            <th>Doctor</th>
            {summary ? null : <th>Status</th>}
            {summary ? null : <th>Notes</th>}
          </tr>
        </thead>
        <tbody>
          {records.map((record) => (
            <tr key={record.id}>
              <td>{record.date}</td>
              <td>{record.type}</td>
              {summary ? null : <td>{record.diagnosis}</td>}
              <td>{record.doctor}</td>
              {summary ? null : (
                <td>
                  <span className={`badge badge-${record.status}`}>{record.status}</span>
                </td>
              )}
              {summary ? null : <td>{record.notes}</td>}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
