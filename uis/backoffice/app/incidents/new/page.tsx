"use client";

import { useState } from "react";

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

const ORIGINS = ["customer", "branch", "internal"] as const;

const BRANCHES = [
  "central",
  "austin_north",
  "dallas_uptown",
  "houston_med_center",
  "san_antonio_west",
  "miami_brickell",
  "miami_doral",
  "orlando_east",
  "tampa_bay",
  "atlanta_midtown",
  "savannah",
  "london_city",
  "london_west",
  "manchester_central",
] as const;

/** Friendly per-field validation / API-error messages. */
const FRIENDLY_MESSAGES: Record<string, string> = {
  title: "Title is required.",
  description: "Description is required.",
  category: "Please select a category.",
  status: "Please select a status.",
  origin: "Please select an origin.",
  branch: "Please select a branch.",
};

function labelize(s: string): string {
  return s.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

function validateField(name: string, value: string): string | null {
  switch (name) {
    case "title":
    case "description":
      return value.trim() === "" ? FRIENDLY_MESSAGES[name] : null;
    case "category":
    case "origin":
    case "branch":
      return value === "" ? FRIENDLY_MESSAGES[name] : null;
    default:
      return null;
  }
}

export default function NewIncidentPage() {
  const [origin, setOrigin] = useState("customer");
  const [message, setMessage] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  /** Focus the first field that has an error. */
  function focusFirstError(errors: Record<string, string>): void {
    const fieldOrder = ["title", "description", "category", "origin", "branch"];
    for (const name of fieldOrder) {
      if (errors[name]) {
        const el = document.getElementById(`incident-${name}`);
        el?.focus();
        break;
      }
    }
  }

  /** Remove a single field error (called on input/change). */
  function clearFieldError(name: string) {
    return () => {
      if (fieldErrors[name]) {
        const rest = { ...fieldErrors };
        delete rest[name];
        setFieldErrors(rest);
      }
    };
  }

  async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setMessage("");
    setFieldErrors({});

    const form = new FormData(e.currentTarget);
    const fields: Record<string, string> = {
      title: String(form.get("title") ?? ""),
      description: String(form.get("description") ?? ""),
      category: String(form.get("category") ?? ""),
      status: String(form.get("status") ?? "open"),
      origin: String(form.get("origin") ?? ""),
      branch: String(form.get("branch") ?? ""),
    };

    // ── 1. Client-side validation (no fetch if errors) ──
    const errors: Record<string, string> = {};
    for (const [name, value] of Object.entries(fields)) {
      const err = validateField(name, value);
      if (err) errors[name] = err;
    }
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      setMessage("Please correct the errors below.");
      setTimeout(() => focusFirstError(errors), 0);
      return;
    }

    // ── 2. Submit ──
    setIsSubmitting(true);

    try {
      const res = await fetch("/api/incidents", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(fields),
      });
      const data = await res.json();

      if (!res.ok) {
        // ── 3. Map API field-errors to friendly messages ──
        const apiFieldErrors: Record<string, string> = {};

        if (Array.isArray(data.detail)) {
          for (const d of data.detail) {
            const field = d.loc?.[1];
            if (field && FRIENDLY_MESSAGES[field]) {
              apiFieldErrors[field] = FRIENDLY_MESSAGES[field];
            }
          }
        }

        if (Object.keys(apiFieldErrors).length > 0) {
          setFieldErrors(apiFieldErrors);
          setMessage("Please correct the errors below.");
          setTimeout(() => focusFirstError(apiFieldErrors), 0);
        } else {
          // General friendly banner for unexpected errors
          setMessage("An unexpected error occurred. Please review your input and try again.");
        }
        return;
      }

      // ── 4. Success ──
      window.alert(`Incident ${data.id} created.`);
      window.location.href = "/incidents";
    } catch {
      setMessage("Connection error. Make sure the server is running.");
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <main className="workspace">
      <section className="page-heading" aria-labelledby="page-title">
        <p className="eyebrow">MANAGEMENT <span>/</span> INCIDENTS</p>
        <div className="heading-row">
          <div>
            <h1 id="page-title">New Incident</h1>
            <p className="page-description">
              Manually register an incident in the HealthCore system.
            </p>
          </div>
          <a href="/incidents" className="export-link">
            <span aria-hidden="true">&larr;</span> Back to list
          </a>
        </div>
      </section>

      <div className="form-panel" style={{ maxWidth: "none" }}>
        <form onSubmit={handleSubmit}>
          <div className="form-grid">
            <div className={`form-field${fieldErrors.title ? " has-error" : ""}`}>
              <label htmlFor="incident-title">Title</label>
              <input
                id="incident-title"
                name="title"
                type="text"
                placeholder="Briefly describe the incident"
                onChange={clearFieldError("title")}
              />
              {fieldErrors.title && (
                <p className="field-error" role="alert">{fieldErrors.title}</p>
              )}
            </div>

            <div className={`form-field full-width${fieldErrors.description ? " has-error" : ""}`}>
              <label htmlFor="incident-description">Description</label>
              <div className="phi-warning" role="alert">
                <strong>&#9888; PHI</strong>
                <p>
                  Do not include Protected Health Information (PHI) such as names,
                  social security numbers, medical records, or patient contact details.
                </p>
              </div>
              <textarea
                id="incident-description"
                name="description"
                rows={4}
                placeholder="Detailed description of the incident…"
                onChange={clearFieldError("description")}
              />
              {fieldErrors.description && (
                <p className="field-error" role="alert">{fieldErrors.description}</p>
              )}
            </div>

            <div className={`form-field${fieldErrors.category ? " has-error" : ""}`}>
              <label htmlFor="incident-category">Category</label>
              <select
                id="incident-category"
                name="category"
                onChange={clearFieldError("category")}
              >
                <option value="">-- Select category --</option>
                {CATEGORIES.map((c) => (
                  <option key={c} value={c}>
                    {labelize(c)}
                  </option>
                ))}
              </select>
              {fieldErrors.category && (
                <p className="field-error" role="alert">{fieldErrors.category}</p>
              )}
            </div>

            <div className={`form-field${fieldErrors.origin ? " has-error" : ""}`}>
              <label htmlFor="incident-origin">Origin</label>
              <select
                id="incident-origin"
                name="origin"
                onChange={(e) => {
                  setOrigin(e.target.value);
                  clearFieldError("origin")();
                }}
              >
                <option value="">-- Select origin --</option>
                {ORIGINS.map((o) => (
                  <option key={o} value={o}>
                    {labelize(o)}
                  </option>
                ))}
              </select>
              <p className="field-hint">
                {origin === "branch" ? "Select branch below." : "Report origin."}
              </p>
              {fieldErrors.origin && (
                <p className="field-error" role="alert">{fieldErrors.origin}</p>
              )}
            </div>

            <div
              className={`form-field${origin === "branch" ? " branch-highlight" : ""}${fieldErrors.branch ? " has-error" : ""}`}
            >
              <label htmlFor="incident-branch">Branch</label>
              <select
                id="incident-branch"
                name="branch"
                onChange={clearFieldError("branch")}
              >
                <option value="">-- Select branch --</option>
                {BRANCHES.map((b) => (
                  <option key={b} value={b}>
                    {labelize(b)}
                  </option>
                ))}
              </select>
              {origin === "branch" && (
                <p className="field-hint">
                  &#9733; Select the branch where the incident occurred.
                </p>
              )}
              {fieldErrors.branch && (
                <p className="field-error" role="alert">{fieldErrors.branch}</p>
              )}
            </div>
          </div>

          <div className="form-actions">
            <a href="/incidents" className="secondary-button">Cancel</a>
            <button className="primary-button" type="submit" disabled={isSubmitting}>
              {isSubmitting ? "Creating…" : "Create Incident"}
              <span aria-hidden="true">&rarr;</span>
            </button>
          </div>
        </form>
        {message && <p className="error-message" role="alert">{message}</p>}
      </div>

      <footer className="page-footer">
        <span>HEALTHCORE DIGITAL</span>
        <span>New Incident</span>
      </footer>
    </main>
  );
}
