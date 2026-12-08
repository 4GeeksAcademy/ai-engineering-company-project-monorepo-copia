"use client";

export default function HomePage() {
  return (
    <main className="workspace">
      <section className="page-heading" aria-labelledby="page-title">
        <p className="eyebrow">DASHBOARD <span>/</span> HEALTHCORE</p>
        <div className="heading-row">
          <div>
            <h1 id="page-title">Backoffice</h1>
            <p className="page-description">
              HealthCore operational management &mdash; incidents, suppliers, and data analysis.
            </p>
          </div>
        </div>
      </section>

      <div className="dashboard-grid">
        <a href="/analyze" className="dashboard-card">
          <strong>CSV Analysis</strong>
          <small>Validate and analyze incidents from a file</small>
        </a>
        <a href="/incidents" className="dashboard-card">
          <strong>Incidents</strong>
          <small>Browse and manage registered incidents</small>
        </a>
        <a href="/incidents/new" className="dashboard-card">
          <strong>New Incident</strong>
          <small>Register an incident manually</small>
        </a>
        <a href="/incidents/summary" className="dashboard-card">
          <strong>Summary</strong>
          <small>Aggregated incident metrics</small>
        </a>
        <a href="/suppliers" className="dashboard-card">
          <strong>Suppliers</strong>
          <small>Active supplier directory</small>
        </a>
      </div>

      <footer className="page-footer">
        <span>HEALTHCORE DIGITAL</span>
        <span>Control Panel</span>
      </footer>
    </main>
  );
}
