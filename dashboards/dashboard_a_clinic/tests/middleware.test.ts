import { describe, expect, it } from 'vitest';
import { NextRequest } from 'next/server';
import { middleware } from '@/middleware';

const BASE_URL = 'http://localhost:3001';

function requestFor(path: string, cookie?: string): NextRequest {
  return new NextRequest(new URL(path, BASE_URL), {
    headers: cookie ? { cookie } : undefined,
  });
}

function redirectLocation(response: Response): string | null {
  return response.headers.get('location');
}

describe('middleware auth guards', () => {
  it('redirects /patient to /login without a cookie', () => {
    const response = middleware(requestFor('/patient'));
    expect(response.status).toBe(307);
    expect(redirectLocation(response)).toBe(`${BASE_URL}/login`);
  });

  it('redirects /patient to /login with the wrong role', () => {
    const response = middleware(requestFor('/patient', 'clinic_session=doc-001.doctor'));
    expect(response.status).toBe(307);
    expect(redirectLocation(response)).toBe(`${BASE_URL}/login`);
  });

  it('allows /patient with the patient role', () => {
    const response = middleware(requestFor('/patient', 'clinic_session=pat-001.patient'));
    expect(response.status).not.toBe(307);
    expect(redirectLocation(response)).toBeNull();
  });

  it('redirects /doctor to /login without a cookie', () => {
    const response = middleware(requestFor('/doctor'));
    expect(response.status).toBe(307);
    expect(redirectLocation(response)).toBe(`${BASE_URL}/login`);
  });

  it('redirects /doctor to /login with the wrong role', () => {
    const response = middleware(requestFor('/doctor', 'clinic_session=pat-001.patient'));
    expect(response.status).toBe(307);
    expect(redirectLocation(response)).toBe(`${BASE_URL}/login`);
  });

  it('allows /doctor with the doctor role', () => {
    const response = middleware(requestFor('/doctor', 'clinic_session=doc-001.doctor'));
    expect(response.status).not.toBe(307);
    expect(redirectLocation(response)).toBeNull();
  });

  it('allows unrelated paths through', () => {
    const response = middleware(requestFor('/login'));
    expect(response.status).not.toBe(307);
    expect(redirectLocation(response)).toBeNull();
  });
});
