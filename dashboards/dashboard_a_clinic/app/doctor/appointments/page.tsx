import { redirect } from 'next/navigation';
import { requireRole } from '@/lib/auth';
import { getAppointmentsForDoctor, getPatientById } from '@/lib/data';

export default function DoctorAppointmentsPage() {
  const session = requireRole('doctor');
  if (!session) {
    redirect('/login');
  }

  const appointments = [...getAppointmentsForDoctor(session.userId)].sort((a, b) =>
    `${a.date} ${a.time}`.localeCompare(`${b.date} ${b.time}`),
  );

  return (
    <>
      <div className="topbar">
        <div>
          <h1>Appointments</h1>
          <p>All appointments assigned to you.</p>
        </div>
      </div>
      <div className="content">
        <div className="card">
          <h2 className="card-title">Appointments</h2>
          <p className="card-subtitle">Sorted by date and time.</p>
          {appointments.length === 0 ? (
            <div className="empty">No appointments found.</div>
          ) : (
            <div className="table-wrap">
              <table className="table">
                <thead>
                  <tr>
                    <th>Date</th>
                    <th>Time</th>
                    <th>Patient</th>
                    <th>Reason</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {appointments.map((appointment) => {
                    const patient = getPatientById(appointment.patientId);
                    return (
                      <tr key={appointment.id}>
                        <td>{appointment.date}</td>
                        <td>{appointment.time}</td>
                        <td>{patient ? patient.name : 'Unknown patient'}</td>
                        <td>{appointment.reason}</td>
                        <td>
                          <span className={`badge badge-${appointment.status}`}>
                            {appointment.status}
                          </span>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </>
  );
}
