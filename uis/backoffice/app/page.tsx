"use client";

import {
  FormEvent,
  lazy,
  Suspense,
  useCallback,
  useMemo,
  useState,
} from "react";
import type { AnalysisResult } from "./incidents-types";

/**
 * Lazy Loading 1/2: AnalysisResults (∼5 KB de renderizado de tablas,
 * desgloses, validación). Solo se necesita tras analizar un CSV.
 */
const AnalysisResults = lazy(() => import("./incidents-analysis-results"));

/**
 * Lazy Loading 2/2: SatisfactionChart (∼2 KB, SVG con animaciones
 * y tooltips). Solo se renderiza en la sidebar tras tener resultados.
 * Cada uno con su propio <Suspense>.
 */
const SatisfactionChart = lazy(() => import("./satisfaction-chart"));

const formatNumber = new Intl.NumberFormat("es-ES");

export default function IncidentsPage() {
  const [file, setFile] = useState<File | null>(null);
  const [result, setResult] = useState<AnalysisResult | null>(null);
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  // ── useMemo no trivial: calcular percentiles y stats derivados ─────
  // No es una suma trivial — implica iterar sobre score_distribution
  // para construir percentiles y distribuciones acumuladas. Se ejecuta
  // solo cuando cambia `result.satisfaction`.
  const satisfactionStats = useMemo(() => {
    if (!result?.satisfaction) return null;
    const { average_score, score_distribution, scored_cases } =
      result.satisfaction;
    const entries = Object.entries(score_distribution)
      .map(([score, count]) => ({ score: Number(score), count }))
      .sort((a, b) => a.score - b.score);

    // Distribución acumulada para determinar percentiles
    let cumulative = 0;
    let p25: number | null = null;
    let p50: number | null = null;
    let p75: number | null = null;

    for (const { score, count } of entries) {
      cumulative += count;
      const pct = cumulative / scored_cases;
      if (p25 === null && pct >= 0.25) p25 = score;
      if (p50 === null && pct >= 0.50) p50 = score;
      if (p75 === null && pct >= 0.75) p75 = score;
    }

    return {
      average: average_score,
      totalScored: scored_cases,
      p25,
      p50,
      p75,
      maxScore: entries.length > 0 ? entries[entries.length - 1].score : 0,
      minScore: entries.length > 0 ? entries[0].score : 0,
    };
  }, [result?.satisfaction]);

  const handleExport = useCallback(async () => {
    setError("");
    try {
      const response = await fetch("/api/incidents/results/export");
      if (!response.ok) {
        const payload = await response.json().catch(() => ({}));
        setError(
          typeof payload.detail === "string"
            ? payload.detail
            : "No se pudo exportar el resultado.",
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
  }, []);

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
          typeof payload.detail === "string"
            ? payload.detail
            : "No se pudo analizar el fichero.",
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
          <span>
            HealthCore<span className="brand-divider">/</span>Digital
          </span>
        </a>
        <div className="topbar-context">
          <span className="status-dot" aria-hidden="true" />
          OPERACIONES INTERNAS
        </div>
      </header>

      <section className="page-heading" aria-labelledby="page-title">
        <p className="eyebrow">
          DATOS Y CALIDAD <span>/</span> HEALTHCORE
        </p>
        <div className="heading-row">
          <div>
            <h1 id="page-title">Análisis de incidencias</h1>
            <p className="page-description">
              Validación y resumen de reportes de pacientes, procesados dentro de
              HealthCore.
            </p>
          </div>
          <span className="privacy-tag">
            <span aria-hidden="true">●</span> Procesamiento interno
          </span>
        </div>
      </section>

      <div className="content-grid">
        <aside className="upload-panel" aria-labelledby="upload-title">
          <div className="panel-kicker">
            <span>01</span> NUEVO ANÁLISIS
          </div>
          <h2 id="upload-title">Cargar fichero</h2>
          <p className="upload-copy">
            El CSV se analiza en el servicio interno. Los resultados
            exportables contienen solo métricas agregadas, sin identificadores
            de pacientes.
          </p>
          <form onSubmit={handleSubmit}>
            <label className="file-picker" htmlFor="incident-file">
              <span className="file-glyph" aria-hidden="true">
                ＋
              </span>
              <span className="file-picker-copy">
                <strong>{file ? file.name : "Seleccionar fichero CSV"}</strong>
                <small>
                  {file
                    ? `${(file.size / 1024).toFixed(1)} KB`
                    : "CSV · UTF-8"}
                </small>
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
            <button
              className="primary-button"
              type="submit"
              disabled={isSubmitting || !file}
            >
              {isSubmitting ? "Analizando…" : "Analizar fichero"}
              <span aria-hidden="true">→</span>
            </button>
          </form>
          {error && (
            <p className="error-message" role="alert">
              {error}
            </p>
          )}
          <div className="privacy-note">
            <span className="privacy-icon" aria-hidden="true">
              i
            </span>
            <p>
              Los registros inválidos se contabilizan y se excluyen de los
              agregados.
            </p>
          </div>

          {/* ── Satisfacción (cargado con lazy, solo con datos) ── */}
          {result && satisfactionStats && (
            <div className="satisfaction-sidebar">
              <div className="panel-kicker">
                <span>03</span> SATISFACCIÓN
              </div>
              <Suspense
                fallback={
                  <div className="chart-loading">Cargando gráfico…</div>
                }
              >
                <SatisfactionChart
                  distribution={result.satisfaction.score_distribution}
                  totalCases={satisfactionStats.totalScored}
                />
              </Suspense>
              <dl className="satisfaction-stats">
                <div>
                  <dt>Media</dt>
                  <dd>
                    {satisfactionStats.average?.toFixed(2) ?? "—"} / 5
                  </dd>
                </div>
                <div>
                  <dt>P25</dt>
                  <dd>{satisfactionStats.p25 ?? "—"}</dd>
                </div>
                <div>
                  <dt>P50 (mediana)</dt>
                  <dd>{satisfactionStats.p50 ?? "—"}</dd>
                </div>
                <div>
                  <dt>P75</dt>
                  <dd>{satisfactionStats.p75 ?? "—"}</dd>
                </div>
              </dl>
            </div>
          )}
        </aside>

        <section
          className="results"
          aria-live="polite"
          aria-busy={isSubmitting}
        >
          {result ? (
            <Suspense
              fallback={
                <div className="loading-placeholder">
                  Cargando resultados…
                </div>
              }
            >
              <AnalysisResults
                result={result}
                onExport={handleExport}
              />
            </Suspense>
          ) : (
            <div className="empty-state">
              <div className="empty-mark" aria-hidden="true">
                ∑
              </div>
              <p className="panel-kicker">ESPERANDO DATOS</p>
              <h2>El resumen aparecerá aquí</h2>
              <p>
                Selecciona un CSV de incidencias y ejecuta el análisis para ver
                sus métricas.
              </p>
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