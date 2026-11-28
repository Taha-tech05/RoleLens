import { NextResponse } from 'next/server';
import type { NextRequest } from 'next/server';

export function middleware(request: NextRequest) {
  const raw = request.cookies.get('clinic_session')?.value;
  const role = raw?.split('.')[1];
  const { pathname } = request.nextUrl;

  if (pathname.startsWith('/patient') && role !== 'patient') {
    return NextResponse.redirect(new URL('/login', request.url));
  }

  if (pathname.startsWith('/doctor') && role !== 'doctor') {
    return NextResponse.redirect(new URL('/login', request.url));
  }

  return NextResponse.next();
}

export const config = {
  matcher: ['/patient/:path*', '/doctor/:path*'],
};
