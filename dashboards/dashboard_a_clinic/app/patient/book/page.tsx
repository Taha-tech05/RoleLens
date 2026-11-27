import { redirect } from 'next/navigation';
import { requireRole } from '@/lib/auth';
import { getDoctors } from '@/lib/data';
import BookingForm from './BookingForm';

export default function BookPage() {
  const session = requireRole('patient');
  if (!session) {
    redirect('/login');
  }

  const doctors = getDoctors().map((doctor) => ({
    id: doctor.id,
    name: doctor.name,
  }));

  return (
    <>
      <div className="topbar">
        <div>
          <h1>Book Appointment</h1>
          <p>Schedule a visit with one of our doctors.</p>
        </div>
      </div>
      <div className="content">
        <div className="card">
          <h2 className="card-title">New appointment</h2>
          <p className="card-subtitle">Choose a doctor, date, and time that works for you.</p>
          <BookingForm
            patientId={session.userId}
            patientName={session.name}
            doctors={doctors}
          />
        </div>
      </div>
    </>
  );
}
