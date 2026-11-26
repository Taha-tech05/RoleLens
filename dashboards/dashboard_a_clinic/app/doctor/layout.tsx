import { redirect } from 'next/navigation';
import Sidebar from '@/components/Sidebar';
import { requireRole } from '@/lib/auth';

const links = [
  { href: '/doctor', label: 'Overview' },
  { href: '/doctor/patients', label: 'Patients' },
  { href: '/doctor/appointments', label: 'Appointments' },
];

export default function DoctorLayout({ children }: { children: React.ReactNode }) {
  const session = requireRole('doctor');
  if (!session) {
    redirect('/login');
  }

  return (
    <div className="app-shell">
      <Sidebar heading="Doctor" userName={session.name} links={links} />
      <div className="main">{children}</div>
    </div>
  );
}
