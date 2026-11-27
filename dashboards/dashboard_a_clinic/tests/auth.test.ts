import { describe, expect, it } from 'vitest';
import { decodeSession, encodeSession } from '@/lib/auth';
import type { Session } from '@/lib/types';

describe('encodeSession / decodeSession', () => {
  it('round-trips a valid patient session', () => {
    const session: Session = { userId: 'pat-001', role: 'patient', name: 'Sara Ahmed' };
    const raw = encodeSession(session);
    expect(raw).toBe('pat-001.patient');
    expect(decodeSession(raw)).toEqual(session);
  });

  it('round-trips a valid doctor session', () => {
    const session: Session = { userId: 'doc-001', role: 'doctor', name: 'Dr. Lina Haddad' };
    const raw = encodeSession(session);
    expect(raw).toBe('doc-001.doctor');
    expect(decodeSession(raw)).toEqual(session);
  });

  it('returns null for an undefined cookie', () => {
    expect(decodeSession(undefined)).toBeNull();
  });

  it('returns null for a malformed cookie', () => {
    expect(decodeSession('garbage')).toBeNull();
    expect(decodeSession('')).toBeNull();
    expect(decodeSession('pat-001')).toBeNull();
    expect(decodeSession('pat-001.')).toBeNull();
  });

  it('returns null for an invalid role', () => {
    expect(decodeSession('pat-001.admin')).toBeNull();
  });

  it('returns null when the role does not match the user', () => {
    expect(decodeSession('pat-001.doctor')).toBeNull();
    expect(decodeSession('doc-001.patient')).toBeNull();
  });

  it('returns null for an unknown user', () => {
    expect(decodeSession('pat-999.patient')).toBeNull();
  });
});
