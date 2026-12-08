"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

const CATEGORIES = [
  "clinical_equipment",
  "it_system",
  "billing_error",
  "compliance_breach",
  "patient_experience",
  "staff_issue",
  "facility_issue",
  "referral_issue",
  "other",
] as const;

const STATUSES = ["open", "in_progress", "resolved", "discarded"] as const;
const ORIGINS = ["customer", "branch", "internal"] as const;
const BRANCHES = [
  "central", "austin_north", "dallas_uptown", "houston_med_center",
  "san_antonio_west", "miami_brickell", "miami_doral", "orlando_east",
  "tampa_bay", "atlanta_midtown", "savannah",
  "london_city", "london_west", "manchester_central",
] as const;

type Incident = {
  id: number;
  title: string;
  category: string;
  status: string;
  origin: string;
  branch: string;
  created_at: string;
};

type Paginated = {
  items: Incident[];
  total: number;
  page: number;
  size: number;
};

const STATUS_TRANSITIONS: Record<string, string[]> = {
  open: ["in_progress", "discarded"],
  in_progress: ["resolved", "discarded"],
  resolved: [],
  discarded: [],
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

export default function IncidentsPage() {
  const [data, setData] = useState<Paginated | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [statusChangeError, setStatusChangeError] = useState("");

  // Filters
  const [fCategory, setFCategory] = useState("");
  const [fStatus, setFStatus] = useState("");
  const [fOrigin, setFOrigin] = useState("");
  const [fBranch, setFBranch] = useState("");

  function buildUrl(): string {
    const params = new URLSearchParams();
    if (fCategory) params.set("category", fCategory);
    if (fStatus) params.set("status", fStatus);
    if (fOrigin) params.set("origin", fOrigin);
    if (fBranch) params.set("branch", fBranch);
    const qs = params.toString();
    return `/api/incidents${qs ? "?" + qs.toString() : ""}`;
  }

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await fetch(buildUrl());
      if (!res.ok) {
        setError(`Error HTTP ${res.status}`);
        setData(null);
        return;
      }
      setData((await res.json()) as Paginated);
    } catch {
      setError("Connection error with the server.");
      setData(null);
    } finally {
      setLoading(false);
    }
  }, [fCategory, fStatus, fOrigin, fBranch]);

  useEffect(() => {
    void load();
  }, [load]);

  async function changeStatus(incident: Incident, newStatus: string) {
    setStatusChangeError("");
    try {
      const res = await fetch(`/api/incidents/${incident.id}/status`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status: newStatus }),
      });
      const payload = await res.json();
      if (!res.ok) {
        const msg =
          payload.detail ??
          (typeof payload.error?.message === "string" ? payload.error.message : null) ??
          `HTTP ${res.status}`;
        setStatusChangeError(`Error changing status of #${incident.id}: ${msg}`);
        return;
      }
      void load(); // refresh
    } catch {
      setStatusChangeError(`Connection error while changing status of #${incident.id}.`);
    }
  }

  const total = data?.total ?? 0;
  const items = data?.items ?? [];

  return (
    <main className="workspace">
      <section className="page-heading" aria-labelledby="page-title">
        <p className="eyebrow">MANAGEMENT <span>/</span> INCIDENTS</p>
        <div className="heading-row">
          <div>
            <h1 id="page-title">Incidents</h1>
            <p className="page-description">
              List of incidents registered in HealthCore.
            </p>
          </div>
          <div style={{ display: "flex", gap: "10px", alignItems: "center" }}>
            <span className="status-dot" aria-hidden="true" />
            <strong style={{ fontFamily: "Georgia, serif", fontSize: "20px" }}>
              {total}
            </strong>
            <small style={{ color: "var(--muted)", fontSize: "10px" }}>
              records
            </small>
            <a href="/incidents/new" className="export-link">
              <span aria-hidden="true">+</span> New Incident
            </a>
          </div>
        </div>
      </section>

      {/* Filters */}
      <div className="filter-bar">
        <div className="filter-group">
          <label htmlFor="filter-category">Category</label>
          <select id="filter-category" value={fCategory} onChange={(e) => setFCategory(e.target.value)}>
            <option value="">All</option>
            {CATEGORIES.map((c) => (
              <option key={c} value={c}>{labelize(c)}</option>
            ))}
          </select>
        </div>
        <div className="filter-group">
          <label htmlFor="filter-status">Status</label>
          <select id="filter-status" value={fStatus} onChange={(e) => setFStatus(e.target.value)}>
            <option value="">All</option>
            {STATUSES.map((s) => (
              <option key={s} value={s}>{labelize(s)}</option>
            ))}
          </select>
        </div>
        <div className="filter-group">
          <label htmlFor="filter-origin">Origin</label>
          <select id="filter-origin" value={fOrigin} onChange={(e) => setFOrigin(e.target.value)}>
            <option value="">All</option>
            {ORIGINS.map((o) => (
              <option key={o} value={o}>{labelize(o)}</option>
            ))}
          </select>
        </div>
        <div className="filter-group">
          <label htmlFor="filter-branch">Branch</label>
          <select id="filter-branch" value={fBranch} onChange={(e) => setFBranch(e.target.value)}>
            <option value="">All</option>
            {BRANCHES.map((b) => (
              <option key={b} value={b}>{labelize(b)}</option>
            ))}
          </select>
        </div>
        <button className="primary-button" type="button" onClick={() => void load()}>
          Filter
          <span aria-hidden="true">&rarr;</span>
        </button>
      </div>

      {statusChangeError && (
        <p className="error-message" role="alert">{statusChangeError}</p>
      )}

      {/* Results */}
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
      ) : items.length === 0 ? (
        <div className="empty-state">
          <div className="empty-mark" aria-hidden="true">0</div>
          <h2>No incidents</h2>
          <p>No incidents match the selected filters.</p>
          <a href="/incidents/new" className="export-link" style={{ marginTop: "16px" }}>
            <span aria-hidden="true">+</span> Create first incident
          </a>
        </div>
      ) : (
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">ID</th>
                <th scope="col">Title</th>
                <th scope="col">Category</th>
                <th scope="col">Status</th>
                <th scope="col">Origin</th>
                <th scope="col">Branch</th>
                <th scope="col">Created</th>
                <th scope="col">Action</th>
              </tr>
            </thead>
            <tbody>
              {items.map((inc) => (
                <tr key={inc.id}>
                  <td>{inc.id}</td>
                  <td>{inc.title}</td>
                  <td>{labelize(inc.category)}</td>
                  <td>
                    <span className={`status-badge ${STATUS_BADGE_CLASS[inc.status] ?? ""}`}>
                      {labelize(inc.status)}
                    </span>
                  </td>
                  <td>{labelize(inc.origin)}</td>
                  <td>{inc.branch ? labelize(inc.branch) : "—"}</td>
                  <td style={{ whiteSpace: "nowrap", fontVariantNumeric: "tabular-nums" }}>
                    {inc.created_at}
                  </td>
                  <td>
                    {STATUS_TRANSITIONS[inc.status]?.length ? (
                      <span className="inline-status">
                        <select
                          id={`status-select-${inc.id}`}
                          aria-label={`New status for #${inc.id}`}
                        >
                          <option value="">Change to…</option>
                          {STATUS_TRANSITIONS[inc.status].map((s) => (
                            <option key={s} value={s}>{labelize(s)}</option>
                          ))}
                        </select>
                        <button
                          type="button"
                          onClick={() => {
                            const sel = document.getElementById(
                              `status-select-${inc.id}`
                            ) as HTMLSelectElement | null;
                            if (sel && sel.value) {
                              void changeStatus(inc, sel.value);
                            }
                          }}
                        >
                          OK
                        </button>
                      </span>
                    ) : (
                      <span style={{ color: "var(--muted)", fontSize: "10px" }}>
                        No changes
                      </span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <footer className="page-footer">
        <span>HEALTHCORE DIGITAL</span>
        <span>Incidents list</span>
      </footer>
    </main>
  );
}
