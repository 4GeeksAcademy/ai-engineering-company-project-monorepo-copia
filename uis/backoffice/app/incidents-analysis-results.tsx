"use client";

import type { AnalysisResult } from "./incidents-types";

const formatNumber = new Intl.NumberFormat("es-ES");
const formatPercent = new Intl.NumberFormat("es-ES", {
  minimumFractionDigits: 1,
  maximumFractionDigits: 1,
});

const RULE_LABELS: Record<string, string> = {
  missing_clinic_id: "clinic_id faltante o inválido",
  country_mismatch: "País no coincide con la clínica",
  missing_category: "Categoría faltante o inválida",
  empty_description: "Descripción vacía o demasiado corta",
  missing_patient_id: "Falta patient_id o formato incorrecto",
  closed_without_score: "Caso cerrado sin puntaje de satisfacción",
  score_out_of_range: "Puntaje fuera del rango 1–5",
  unknown_status: "Estado vacío o no válido",
  malformed_row: "Fila con columnas adicionales",
};
const REQUIRED_RULES = Object.keys(RULE_LABELS).slice(0, 7);

const CATEGORY_LABELS: Record<string, string> = {
  APPOINTMENT: "Citas",
  BILLING: "Facturación",
  CLINICAL_CARE: "Atención clínica",
  ACCESSIBILITY: "Accesibilidad",
  ADMINISTRATIVE: "Administrativo",
};
const STATUS_LABELS: Record<string, string> = {
  OPEN: "Abierto",
  CLOSED: "Cerrado",
  DISCARDED: "Descartado",
};
const COUNTRY_LABELS: Record<string, string> = {
  US: "Estados Unidos",
  UK: "Reino Unido",
};
const SCORE_LABELS: Record<string, string> = {
  "1": "Puntaje 1 · muy insatisfecho",
  "2": "Puntaje 2 · insatisfecho",
  "3": "Puntaje 3 · neutral",
  "4": "Puntaje 4 · satisfecho",
  "5": "Puntaje 5 · muy satisfecho",
};

type Row = { label: string; count: number; percentage: number };

function groupRows(values: Record<string, { count: number; percentage: number }>, labels: Record<string, string>): Row[] {
  return Object.entries(values).map(([key, stat]) => ({
    label: labels[key] ? `${labels[key]} (${key})` : key,
    count: stat.count,
    percentage: stat.percentage,
  }));
}

function scoreRows(distribution: Record<string, number>, scored: number): Row[] {
  return Object.entries(distribution).map(([score, count]) => ({
    label: SCORE_LABELS[score] ?? `Puntaje ${score}`,
    count,
    percentage: scored > 0 ? Math.round((count * 1000) / scored) / 10 : 0,
  }));
}

function visibleRules(byRule: Record<string, number>): [string, number][] {
  const ordered = Object.keys(RULE_LABELS);
  const extras = Object.keys(byRule).filter((rule) => !ordered.includes(rule));
  return [...ordered, ...extras]
    .filter((rule) => REQUIRED_RULES.includes(rule) || (byRule[rule] ?? 0) > 0)
    .map((rule) => [rule, byRule[rule] ?? 0]);
}

function BreakdownTable({
  title,
  rows,
  emptyLabel,
  countHeader,
  percentHeader,
}: {
  title: string;
  rows: Row[];
  emptyLabel: string;
  countHeader: string;
  percentHeader: string;
}) {
  return (
    <section className="breakdown-section">
      <div className="section-heading">
        <h2>{title}</h2>
        <span>{formatNumber.format(rows.length)} grupos</span>
      </div>
      {rows.length === 0 ? (
        <p className="empty-breakdown">{emptyLabel}</p>
      ) : (
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">Nombre</th>
                <th scope="col">{countHeader}</th>
                <th scope="col">{percentHeader}</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.label}>
                  <td>{row.label}</td>
                  <td>{formatNumber.format(row.count)}</td>
                  <td>{formatPercent.format(row.percentage)} %</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

export default function AnalysisResults({
  result,
  onExport,
}: {
  result: AnalysisResult;
  onExport: () => void;
}) {
  const satisfaction = result.satisfaction;

  return (
    <>
      <div className="results-header">
        <div>
          <div className="panel-kicker"><span>02</span> RESUMEN DEL ANÁLISIS</div>
          <h2>Resultados</h2>
        </div>
        <button className="export-link" type="button" onClick={onExport}>
          <span aria-hidden="true">↓</span> Exportar CSV
        </button>
      </div>

      <div className="metric-grid">
        <article className="metric metric-dark">
          <span>PROCESADOS</span>
          <strong>{formatNumber.format(result.total_records)}</strong>
          <small>Registros leídos</small>
        </article>
        <article className="metric">
          <span>VÁLIDOS</span>
          <strong>{formatNumber.format(result.valid_records)}</strong>
          <small>Incluidos en métricas</small>
        </article>
        <article className={`metric ${result.invalid_records > 0 ? "metric-alert" : ""}`}>
          <span>INVÁLIDOS</span>
          <strong>{formatNumber.format(result.invalid_records)}</strong>
          <small>Excluidos del análisis</small>
        </article>
        <article className="metric">
          <span>SATISFACCIÓN</span>
          <strong>
            {satisfaction.average_score === null ? "—" : satisfaction.average_score.toFixed(2)}
          </strong>
          <small>
            Media / 5 · {formatNumber.format(satisfaction.scored_cases)} de{" "}
            {formatNumber.format(satisfaction.closed_cases)} cerrados con puntaje
          </small>
        </article>
      </div>

      {result.invalid_records > 0 && (
        <section className="validation-report" aria-labelledby="invalid-title">
          <div className="validation-header">
            <div>
              <p className="panel-kicker">VALIDACIÓN</p>
              <h3 id="invalid-title">
                El fichero contiene registros inválidos: requieren revisión
              </h3>
            </div>
            <strong>{formatNumber.format(result.invalid_records)}</strong>
          </div>
          <ul className="reason-list">
            {visibleRules(result.invalid_by_rule).map(([rule, count]) => (
              <li key={rule}>
                <span>{RULE_LABELS[rule] ?? rule}</span>
                <strong>{formatNumber.format(count)}</strong>
              </li>
            ))}
          </ul>
          <p className="row-list-label">
            Por privacidad no se muestran identificadores de pacientes ni datos de las filas.
          </p>
        </section>
      )}

      <div className="breakdown-grid">
        <BreakdownTable
          title="Por categoría"
          rows={groupRows(result.categories, CATEGORY_LABELS)}
          emptyLabel="Sin categorías válidas."
          countHeader="Incidencias"
          percentHeader="% sobre válidos"
        />
        <BreakdownTable
          title="Por estado"
          rows={groupRows(result.statuses, STATUS_LABELS)}
          emptyLabel="Sin estados válidos."
          countHeader="Incidencias"
          percentHeader="% sobre válidos"
        />
        <BreakdownTable
          title="Por país"
          rows={groupRows(result.countries, COUNTRY_LABELS)}
          emptyLabel="Sin países válidos."
          countHeader="Incidencias"
          percentHeader="% sobre válidos"
        />
        <BreakdownTable
          title="Satisfacción (casos cerrados)"
          rows={scoreRows(satisfaction.score_distribution, satisfaction.scored_cases)}
          emptyLabel="Sin puntajes registrados."
          countHeader="Casos"
          percentHeader="% sobre puntuados"
        />
      </div>
    </>
  );
}