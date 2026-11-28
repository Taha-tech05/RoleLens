"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";

const NAV = [
  ["/setup", "Setup"],
  ["/dashboards", "Dashboards"],
  ["/persona-engine", "Persona Engine"],
  ["/runs", "Runs"],
  ["/results", "Results"],
  ["/report", "Report"],
  ["/review", "Review"],
  ["/compare", "Before / after"],
] as const;

export function Navbar() {
  const pathname = usePathname();
  return (
    <header className="site-header">
      <Link href="/" className="brand-link">
        <span className="brand-orb" aria-hidden="true" />
        <span>RoleLens</span>
        <span className="brand-tag">3D Audit Lab</span>
      </Link>
      <nav aria-label="Main">
        {NAV.map(([href, label]) => {
          const active = pathname === href || pathname.startsWith(`${href}/`);
          return (
            <Link key={href} href={href} className={active ? "active" : undefined}>
              {label}
            </Link>
          );
        })}
      </nav>
    </header>
  );
}
