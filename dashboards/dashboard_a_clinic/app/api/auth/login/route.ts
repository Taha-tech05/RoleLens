import { NextResponse } from 'next/server';
import { SESSION_COOKIE } from '@/lib/auth';
import { users } from '@/lib/data';

export async function POST(request: Request) {
  let email = '';
  let password = '';

  try {
    const body = await request.json();
    if (body && typeof body.email === 'string') email = body.email;
    if (body && typeof body.password === 'string') password = body.password;
  } catch {
    return NextResponse.json({ error: 'Invalid email or password' }, { status: 401 });
  }

  const user = users.find(
    (candidate) => candidate.email === email && candidate.password === password,
  );

  if (!user) {
    return NextResponse.json({ error: 'Invalid email or password' }, { status: 401 });
  }

  const response = NextResponse.json({ ok: true, role: user.role, name: user.name });
  response.cookies.set(SESSION_COOKIE, `${user.id}.${user.role}`, {
    httpOnly: true,
    sameSite: 'lax',
    path: '/',
    maxAge: 60 * 60 * 8,
  });

  return response;
}
