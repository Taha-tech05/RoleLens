import { redirect } from 'next/navigation';
import Sidebar from '@/components/Sidebar';
import { requireRole } from '@/lib/auth';

const links = [
  { href: '/patient', label: 'Overview' },
  { href: '/patient/records', label: 'Medical Records' },
  { href: '/patient/book', label: 'Book Appointment' },
];

export default function PatientLayout({ children }: { children: React.ReactNode }) {
  const session = requireRole('patient');
  if (!session) {
    redirect('/login');
  }

  return (
    <div className="app-shell">
      <Sidebar heading="Patient" userName={session.name} links={links} />
      <div className="main">{children}</div>
    </div>
  );
}
