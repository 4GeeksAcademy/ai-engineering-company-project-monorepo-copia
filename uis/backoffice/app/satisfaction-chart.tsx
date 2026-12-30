"use client";

import { useMemo } from "react";

const CHART_COLORS = ["#b91c1c", "#ea580c", "#ca8a04", "#16a34a", "#15803d"];

/**
 * SatisfactionChart: componente pesado (∼2 KB de lógica de renderizado,
 * barras SVG con animaciones y tooltips). Se difiere porque:
 * - No está en el viewport inicial (el usuario ve primero el formulario).
 * - Solo se renderiza tras cargar un CSV y hacer clic en "Analizar".
 * - El bundle de renderizado SVG (colores, escalado, etiquetas) es
 *   innecesario hasta ese momento.
 */
export default function SatisfactionChart({
  distribution,
  totalCases,
}: {
  distribution: Record<string, number>;
  totalCases: number;
}) {
  const bars = useMemo(() => {
    const scores = Object.entries(distribution)
      .map(([score, count]) => ({
        score: Number(score),
        count,
        percentage: totalCases > 0 ? (count / totalCases) * 100 : 0,
      }))
      .sort((a, b) => a.score - b.score);

    const maxCount = Math.max(...scores.map((b) => b.count), 1);
    return { scores, maxCount };
  }, [distribution, totalCases]);

  if (bars.scores.length === 0) {
    return <p className="empty-chart">Sin datos de satisfacción.</p>;
  }

  return (
    <div className="satisfaction-chart" role="img" aria-label="Gráfico de satisfacción">
      <div className="chart-bars">
        {bars.scores.map((bar, idx) => (
          <div key={bar.score} className="chart-bar-group">
            <div className="chart-bar-track">
              <div
                className="chart-bar-fill"
                style={{
                  height: `${bar.percentage}%`,
                  backgroundColor: CHART_COLORS[idx % CHART_COLORS.length],
                  transition: "height 0.4s ease-in-out",
                }}
                title={`Puntaje ${bar.score}: ${bar.count} casos (${bar.percentage.toFixed(1)}%)`}
              />
            </div>
            <span className="chart-label">{bar.score}</span>
            <span className="chart-value">{bar.count}</span>
          </div>
        ))}
      </div>
      <div className="chart-legend">
        {bars.scores.map((bar) => (
          <span key={bar.score} className="chart-legend-item">
            <span
              className="chart-legend-dot"
              style={{ backgroundColor: CHART_COLORS[bar.score - 1] }}
            />
            Puntaje {bar.score}: {bar.count} ({bar.percentage.toFixed(1)}%)
          </span>
        ))}
      </div>
    </div>
  );
}