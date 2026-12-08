import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "HealthCore | Backoffice",
  description: "HealthCore internal management panel.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="antialiased">
      <body className="min-h-full">
        <header className="topbar">
          <a className="brand" href="/" aria-label="HealthCore, home">
            <span className="brand-mark" aria-hidden="true">H</span>
            <span>HealthCore<span className="brand-divider">/</span>Digital</span>
          </a>
          <nav className="topnav" aria-label="Main navigation">
            <a href="/analyze" className="topnav-link">Analyze</a>
            <a href="/incidents" className="topnav-link">Incidents</a>
            <a href="/incidents/new" className="topnav-link">New Incident</a>
            <a href="/incidents/summary" className="topnav-link">Summary</a>
            <a href="/suppliers" className="topnav-link">Suppliers</a>
          </nav>
          <div className="topbar-context">
            <span className="status-dot" aria-hidden="true" />
            Internal Operations
          </div>
        </header>
        {children}
      </body>
    </html>
  );
}
