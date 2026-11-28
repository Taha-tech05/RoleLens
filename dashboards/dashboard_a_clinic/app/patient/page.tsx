import { redirect } from 'next/navigation';
import { requireRole } from '@/lib/auth';
import {
  getAppointmentsForPatient,
  getDoctorById,
  getRecordsForPatient,
} from '@/lib/data';
import RecordsTable from './records/RecordsTable';

export default function PatientOverviewPage() {
  const session = requireRole('patient');
  if (!session) {
    redirect('/login');
  }

  const patientRecords = getRecordsForPatient(session.userId);
  const appointments = getAppointmentsForPatient(session.userId);

  const upcomingAppointments = appointments
    .filter((appointment) => appointment.status === 'scheduled')
    .sort((a, b) => `${a.date}${a.time}`.localeCompare(`${b.date}${b.time}`));

  const completedVisits = appointments.filter(
    (appointment) => appointment.status === 'completed',
  ).length;

  const recentRecords = [...patientRecords]
    .sort((a, b) => b.date.localeCompare(a.date))
    .slice(0, 3);

  const firstName = session.name.split(' ')[0];

  return (
    <>
      <div className="topbar">
        <div>
          <h1>Welcome back, {firstName}</h1>
          <p>Here is a summary of your health records and upcoming appointments.</p>
        </div>
      </div>
      <div className="content">
        <div className="stat-grid">
          <div className="stat-card">
            <div className="stat-label">Total records</div>
            <div className="stat-value">{patientRecords.length}</div>
          </div>
          <div className="stat-card">
            <div className="stat-label">Upcoming appointments</div>
            <div className="stat-value">{upcomingAppointments.length}</div>
          </div>
          <div className="stat-card">
            <div className="stat-label">Completed visits</div>
            <div className="stat-value">{completedVisits}</div>
          </div>
        </div>

        <div className="card">
          <h2 className="card-title">Recent records</h2>
          <p className="card-subtitle">Your three most recent visits.</p>
          <RecordsTable records={recentRecords} summary />
        </div>

        <div className="card">
          <h2 className="card-title">Upcoming appointments</h2>
          <p className="card-subtitle">Scheduled visits with your care team.</p>
          {upcomingAppointments.length === 0 ? (
            <div className="empty">No upcoming appointments.</div>
          ) : (
            <div className="table-wrap">
              <table className="table">
                <thead>
                  <tr>
                    <th>Date</th>
                    <th>Time</th>
                    <th>Doctor</th>
                    <th>Reason</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {upcomingAppointments.map((appointment) => {
                    const doctor = getDoctorById(appointment.doctorId);
                    return (
                      <tr key={appointment.id}>
                        <td>{appointment.date}</td>
                        <td>{appointment.time}</td>
                        <td>{doctor ? doctor.name : 'Unassigned'}</td>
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
