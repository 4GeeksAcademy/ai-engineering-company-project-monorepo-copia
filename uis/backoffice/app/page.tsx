"use client";

import { FormEvent, lazy, Suspense, useState } from "react";
import type { AnalysisResult } from "./types";

const AnalysisResults = lazy(() => import("../components/analysis-results"));

const formatNumber = new Intl.NumberFormat("es-ES");

export default function IncidentsPage() {
  const [file, setFile] = useState<File | null>(null);
  const [result, setResult] = useState<AnalysisResult | null>(null);
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleExport() {
    setError("");
    try {
      const response = await fetch("/api/incidents/results/export");
      if (!response.ok) {
        const payload = await response.json().catch(() => ({}));
        setError(
          typeof payload.detail === "string" ? payload.detail : "No se pudo exportar el resultado.",
        );
        return;
      }
      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement("a");
      link.href = url;
      link.download = "resultados_healthcore.csv";
      link.click();
      URL.revokeObjectURL(url);
    } catch {
      setError("No se pudo conectar con el servicio de análisis.");
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!file) {
      setError("Selecciona un fichero CSV para continuar.");
      return;
    }

    setError("");
    setIsSubmitting(true);
    const formData = new FormData();
    formData.append("file", file);

    try {
      const response = await fetch("/api/incidents/analyze", {
        method: "POST",
        body: formData,
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(
          typeof payload.detail === "string" ? payload.detail : "No se pudo analizar el fichero.",
        );
      }
      setResult(payload as AnalysisResult);
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "No se pudo conectar con el servicio de análisis.",
      );
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <main className="workspace">
      <header className="topbar">
        <a className="brand" href="/" aria-label="HealthCore, inicio">
          <span className="brand-mark" aria-hidden="true">H</span>
          <span>HealthCore<span className="brand-divider">/</span>Digital</span>
        </a>
        <div className="topbar-context">
          <span className="status-dot" aria-hidden="true" />
          OPERACIONES INTERNAS
        </div>
      </header>

      <section className="page-heading" aria-labelledby="page-title">
        <p className="eyebrow">DATOS Y CALIDAD <span>/</span> HEALTHCORE</p>
        <div className="heading-row">
          <div>
            <h1 id="page-title">Análisis de incidencias</h1>
            <p className="page-description">
              Validación y resumen de reportes de pacientes, procesados dentro de HealthCore.
            </p>
          </div>
          <span className="privacy-tag"><span aria-hidden="true">●</span> Procesamiento interno</span>
        </div>
      </section>

      <div className="content-grid">
        <aside className="upload-panel" aria-labelledby="upload-title">
          <div className="panel-kicker"><span>01</span> NUEVO ANÁLISIS</div>
          <h2 id="upload-title">Cargar fichero</h2>
          <p className="upload-copy">
            El CSV se analiza en el servicio interno. Los resultados exportables contienen solo métricas agregadas, sin identificadores de pacientes.
          </p>
          <form onSubmit={handleSubmit}>
            <label className="file-picker" htmlFor="incident-file">
              <span className="file-glyph" aria-hidden="true">＋</span>
              <span className="file-picker-copy">
                <strong>{file ? file.name : "Seleccionar fichero CSV"}</strong>
                <small>{file ? `${(file.size / 1024).toFixed(1)} KB` : "CSV · UTF-8"}</small>
              </span>
              <span className="browse-label">Examinar</span>
            </label>
            <input
              id="incident-file"
              className="file-input"
              type="file"
              accept=".csv,text/csv"
              onChange={(event) => {
                const nextFile = event.target.files?.[0] ?? null;
                setFile(nextFile);
                setError("");
              }}
            />
            <button className="primary-button" type="submit" disabled={isSubmitting || !file}>
              {isSubmitting ? "Analizando…" : "Analizar fichero"}
              <span aria-hidden="true">→</span>
            </button>
          </form>
          {error && <p className="error-message" role="alert">{error}</p>}
          <div className="privacy-note">
            <span className="privacy-icon" aria-hidden="true">i</span>
            <p>Los registros inválidos se contabilizan y se excluyen de los agregados.</p>
          </div>
        </aside>

        <section className="results" aria-live="polite" aria-busy={isSubmitting}>
          {result ? (
            <>
              <div className="results-header">
                <div>
                  <div className="panel-kicker"><span>02</span> RESUMEN DEL ANÁLISIS</div>
                  <h2>Resultados</h2>
                </div>
                <button className="export-link" type="button" onClick={handleExport}>
                  <span aria-hidden="true">↓</span> Exportar CSV
                </button>
              </div>
              <Suspense fallback={<p className="empty-breakdown">Cargando resultados…</p>}>
                <AnalysisResults result={result} />
              </Suspense>
            </>
          ) : (
            <div className="empty-state">
              <div className="empty-mark" aria-hidden="true">∑</div>
              <p className="panel-kicker">ESPERANDO DATOS</p>
              <h2>El resumen aparecerá aquí</h2>
              <p>Selecciona un CSV de incidencias y ejecuta el análisis para ver sus métricas.</p>
            </div>
          )}
        </section>
      </div>
      <footer className="page-footer">
        <span>HEALTHCORE DIGITAL</span>
        <span>Datos operativos</span>
      </footer>
    </main>
  );
}