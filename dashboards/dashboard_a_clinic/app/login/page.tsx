import { redirect } from 'next/navigation';
import { getSession } from '@/lib/auth';
import LoginForm from './LoginForm';

export default function LoginPage() {
  const session = getSession();
  if (session) {
    redirect(session.role === 'doctor' ? '/doctor' : '/patient');
  }

  return (
    <main className="login-page">
      <section className="login-card">
        <div className="login-brand">
          <span className="brand-mark">+</span>
          <div className="brand-text">
            <strong>Clinic Portal</strong>
            <span className="brand-sub">Dashboard A</span>
          </div>
        </div>
        <h1 className="login-title">Sign in</h1>
        <p className="login-subtitle">
          Access your appointments, records, and clinic schedule.
        </p>
        <LoginForm />
        <div className="demo-hint">
          <strong>Demo credentials</strong>
          <p className="muted">
            Patient: <code>sara@example.com</code> / <code>patient123</code>
          </p>
          <p className="muted">
            Doctor: <code>lina@clinic.example</code> / <code>doctor123</code>
          </p>
        </div>
      </section>
    </main>
  );
}
