import { redirect } from 'next/navigation';
import { requireRole } from '@/lib/auth';
import {
  getAppointmentsForDoctor,
  getPatientById,
  getPatients,
  getRecordsForDoctor,
} from '@/lib/data';

export default function DoctorOverviewPage() {
  const session = requireRole('doctor');
  if (!session) {
    redirect('/login');
  }

  const totalPatients = getPatients().length;
  const appointments = getAppointmentsForDoctor(session.userId);
  const scheduledAppointments = appointments.filter(
    (appointment) => appointment.status === 'scheduled',
  );
  const recordsReviewed = getRecordsForDoctor(session.userId).length;
  const upcoming = [...scheduledAppointments].sort((a, b) =>
    `${a.date} ${a.time}`.localeCompare(`${b.date} ${b.time}`),
  );

  return (
    <>
      <div className="topbar">
        <div>
          <h1>Welcome, {session.name}</h1>
          <p>Here is an overview of your patients and upcoming appointments.</p>
        </div>
      </div>
      <div className="content">
        <div className="stat-grid">
          <div className="stat-card">
            <div className="stat-label">Total patients</div>
            <div className="stat-value">{totalPatients}</div>
          </div>
          <div className="stat-card">
            <div className="stat-label">Scheduled appointments</div>
            <div className="stat-value">{scheduledAppointments.length}</div>
          </div>
          <div className="stat-card">
            <div className="stat-label">Records reviewed</div>
            <div className="stat-value">{recordsReviewed}</div>
          </div>
        </div>

        <div className="card">
          <h2 className="card-title">Upcoming Appointments</h2>
          <p className="card-subtitle">Scheduled visits assigned to you.</p>
          {upcoming.length === 0 ? (
            <div className="empty">No upcoming appointments.</div>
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
                  {upcoming.map((appointment) => {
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
