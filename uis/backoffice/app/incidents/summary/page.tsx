"use client";

import { useCallback, useEffect, useState } from "react";

type StatusEntry = { status: string; count: number };
type CategoryEntry = { category: string; count: number };
type OriginEntry = { origin: string; count: number };
type BranchEntry = { branch: string; count: number };

type Summary = {
  total: number;
  by_status: StatusEntry[];
  by_category: CategoryEntry[];
  by_origin: OriginEntry[];
  by_branch: BranchEntry[];
};

function labelize(s: string): string {
  return s.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

const STATUS_BADGE_CLASS: Record<string, string> = {
  open: "status-badge-open",
  in_progress: "status-badge-in_progress",
  resolved: "status-badge-resolved",
  discarded: "status-badge-discarded",
};

export default function SummaryPage() {
  const [summary, setSummary] = useState<Summary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await fetch("/api/incidents/summary");
      if (!res.ok) {
        setError(`Error HTTP ${res.status}`);
        setSummary(null);
        return;
      }
      setSummary((await res.json()) as Summary);
    } catch {
      setError("Connection error with the server.");
      setSummary(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <main className="workspace">
      <section className="page-heading" aria-labelledby="page-title">
        <p className="eyebrow">METRICS <span>/</span> INCIDENTS</p>
        <div className="heading-row">
          <div>
            <h1 id="page-title">Summary</h1>
            <p className="page-description">
              Aggregated metrics for all incidents registered in HealthCore.
            </p>
          </div>
          <button
            className="export-link"
            type="button"
            onClick={() => void load()}
          >
            <span aria-hidden="true">&#8635;</span> Refresh
          </button>
        </div>
      </section>

      {loading ? (
        <div className="empty-state">
          <div className="empty-mark" aria-hidden="true">&#8595;</div>
          <h2>Loading…</h2>
          <p>Waiting for server response.</p>
        </div>
      ) : error ? (
        <div className="empty-state">
          <div className="empty-mark" aria-hidden="true">!</div>
          <h2>Error</h2>
          <p>{error}</p>
        </div>
      ) : !summary || summary.total === 0 ? (
        <div className="empty-state summary-empty">
          <div className="empty-mark" aria-hidden="true">0</div>
          <h2>No data</h2>
          <p>
            No incidents registered. Once incidents are created,
            aggregated metrics will appear here.
          </p>
          <a href="/incidents/new" className="export-link" style={{ marginTop: "16px" }}>
            <span aria-hidden="true">+</span> Create first incident
          </a>
        </div>
      ) : (
        <>
          {/* Total metric */}
          <div className="metric-grid" style={{ marginBottom: "20px" }}>
            <article className="metric metric-dark">
              <span>TOTAL</span>
              <strong>{summary.total}</strong>
              <small>Registered incidents</small>
            </article>
          </div>

          {/* By status */}
          <div className="breakdown-grid">
            <section className="breakdown-section">
              <div className="section-heading">
                <h2>By status</h2>
                <span>{summary.by_status.length} statuses</span>
              </div>
              {summary.by_status.length === 0 ? (
                <p className="empty-breakdown">No data.</p>
              ) : (
                <div className="table-scroll">
                  <table>
                    <thead>
                      <tr>
                        <th scope="col">Status</th>
                        <th scope="col">Count</th>
                      </tr>
                    </thead>
                    <tbody>
                      {summary.by_status.map((entry) => (
                        <tr key={entry.status}>
                          <td>
                            <span
                              className={`status-badge ${STATUS_BADGE_CLASS[entry.status] ?? ""}`}
                            >
                              {labelize(entry.status)}
                            </span>
                          </td>
                          <td>{entry.count}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            <section className="breakdown-section">
              <div className="section-heading">
                <h2>By category</h2>
                <span>{summary.by_category.length} categories</span>
              </div>
              {summary.by_category.length === 0 ? (
                <p className="empty-breakdown">No data.</p>
              ) : (
                <div className="table-scroll">
                  <table>
                    <thead>
                      <tr>
                        <th scope="col">Category</th>
                        <th scope="col">Count</th>
                      </tr>
                    </thead>
                    <tbody>
                      {summary.by_category.map((entry) => (
                        <tr key={entry.category}>
                          <td>{labelize(entry.category)}</td>
                          <td>{entry.count}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </div>

          {/* By origin */}
          <div className="breakdown-grid" style={{ marginTop: "14px" }}>
            <section className="breakdown-section">
              <div className="section-heading">
                <h2>By origin</h2>
                <span>{summary.by_origin.length} origins</span>
              </div>
              {summary.by_origin.length === 0 ? (
                <p className="empty-breakdown">No data.</p>
              ) : (
                <div className="table-scroll">
                  <table>
                    <thead>
                      <tr>
                        <th scope="col">Origin</th>
                        <th scope="col">Count</th>
                      </tr>
                    </thead>
                    <tbody>
                      {summary.by_origin.map((entry) => (
                        <tr key={entry.origin}>
                          <td>{labelize(entry.origin)}</td>
                          <td>{entry.count}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            <section className="breakdown-section">
              <div className="section-heading">
                <h2>By branch</h2>
                <span>{summary.by_branch.length} branches</span>
              </div>
              {summary.by_branch.length === 0 ? (
                <p className="empty-breakdown">No data.</p>
              ) : (
                <div className="table-scroll">
                  <table>
                    <thead>
                      <tr>
                        <th scope="col">Branch</th>
                        <th scope="col">Count</th>
                      </tr>
                    </thead>
                    <tbody>
                      {summary.by_branch.map((entry) => (
                        <tr key={entry.branch}>
                          <td>{labelize(entry.branch)}</td>
                          <td>{entry.count}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </div>
        </>
      )}

      <footer className="page-footer">
        <span>HEALTHCORE DIGITAL</span>
        <span>Incidents summary</span>
      </footer>
    </main>
  );
}
