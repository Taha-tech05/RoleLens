'use client';

import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';

export interface SidebarLink {
  href: string;
  label: string;
}

interface SidebarProps {
  heading: string;
  links: SidebarLink[];
  userName: string;
}

function isActive(pathname: string, href: string): boolean {
  if (pathname === href) return true;
  return href !== '/' && pathname.startsWith(`${href}/`);
}

export default function Sidebar({ heading, links, userName }: SidebarProps) {
  const pathname = usePathname();
  const router = useRouter();

  async function handleLogout() {
    await fetch('/api/auth/logout', { method: 'POST' });
    router.push('/login');
    router.refresh();
  }

  return (
    <aside className="sidebar">
      <div className="sidebar-brand">
        <span className="brand-mark">+</span>
        <div className="brand-text">
          <strong>Clinic Portal</strong>
          <span className="brand-sub">{heading}</span>
        </div>
      </div>
      <nav className="sidebar-nav" aria-label="Main navigation">
        {links.map((link) => (
          <Link
            key={link.href}
            href={link.href}
            className={isActive(pathname, link.href) ? 'sidebar-link active' : 'sidebar-link'}
          >
            {link.label}
          </Link>
        ))}
      </nav>
      <div className="sidebar-footer">
        <span className="sidebar-user">{userName}</span>
        <button type="button" className="btn btn-ghost" onClick={handleLogout}>
          Sign out
        </button>
      </div>
    </aside>
  );
}
