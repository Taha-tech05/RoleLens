import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: "RoleLens",
  description: "Persona-based usability audits for role-based dashboards",
};

const NAV = [
  ["/setup", "Setup"],
  ["/runs", "Runs"],
  ["/report", "Report"],
  ["/review", "Review"],
  ["/compare", "Before / after"],
];

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>
        <header>
          <strong>RoleLens</strong>
          <nav aria-label="Main">
            {NAV.map(([href, label]) => (
              <Link key={href} href={href}>{label}</Link>
            ))}
          </nav>
        </header>
        <main>{children}</main>
      </body>
    </html>
  );
}
