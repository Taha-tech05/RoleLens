import { cookies } from 'next/headers';
import { getUserById } from './data';
import type { Role, Session } from './types';

export const SESSION_COOKIE = 'clinic_session';

export function encodeSession(session: Session): string {
  return `${session.userId}.${session.role}`;
}

export function decodeSession(raw: string | undefined): Session | null {
  if (!raw) return null;
  const [userId, role] = raw.split('.');
  if (!userId || (role !== 'patient' && role !== 'doctor')) return null;
  const user = getUserById(userId);
  if (!user || user.role !== role) return null;
  return { userId: user.id, role: user.role, name: user.name };
}

export function getSession(): Session | null {
  const raw = cookies().get(SESSION_COOKIE)?.value;
  return decodeSession(raw);
}

export function requireRole(role: Role): Session | null {
  const session = getSession();
  if (!session || session.role !== role) return null;
  return session;
}
