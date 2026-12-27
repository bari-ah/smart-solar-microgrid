import type { SimulationHistoryRecord } from "./types";

interface TrendChartProps {
  title: string;
  unit: string;
  color: string;
  records: SimulationHistoryRecord[];
  valueFor: (
    record: SimulationHistoryRecord,
  ) => number | null | undefined;
}

const chartWidth = 360;
const chartHeight = 176;
const chartLeft = 48;
const chartRight = 348;
const chartTop = 14;
const chartBottom = 126;

const valueFormatter = new Intl.NumberFormat(undefined, {
  maximumFractionDigits: 2,
});

function formatValue(value: number, unit: string): string {
  return `${valueFormatter.format(value)} ${unit}`;
}

export default function TrendChart({
  title,
  unit,
  color,
  records,
  valueFor,
}: TrendChartProps) {
  const chronologicalRecords = [...records].reverse();
  const values = chronologicalRecords.map((record) => {
    const value = valueFor(record);
    return typeof value === "number" && Number.isFinite(value) && value >= 0
      ? value
      : null;
  });
  const validValues = values.filter((value): value is number => value !== null);
  const axisMaximum = Math.max(1, ...validValues);
  const plotHeight = chartBottom - chartTop;
  const plotWidth = chartRight - chartLeft;
  const xForIndex = (index: number) =>
    chronologicalRecords.length > 1
      ? chartLeft + (index / (chronologicalRecords.length - 1)) * plotWidth
      : chartLeft + plotWidth / 2;
  const yForValue = (value: number) =>
    chartTop + ((axisMaximum - value) / axisMaximum) * plotHeight;

  const plottedPoints = values.flatMap((value, index) =>
    value === null
      ? []
      : [
          {
            id: chronologicalRecords[index].id,
            value,
            x: xForIndex(index),
            y: yForValue(value),
          },
        ],
  );
  const lineSegments = values.flatMap((value, index) => {
    const nextValue = values[index + 1];
    if (value === null || nextValue === null || nextValue === undefined) return [];
    return [
      `M ${xForIndex(index)} ${yForValue(value)} L ${xForIndex(index + 1)} ${yForValue(nextValue)}`,
    ];
  });
  const oldestPoint = plottedPoints[0];
  const newestPoint = plottedPoints[plottedPoints.length - 1];
  const summary =
    oldestPoint && newestPoint
      ? `${plottedPoints.length} of ${records.length} records have valid non-negative ${title.toLowerCase()} values. Oldest plotted: simulation ${oldestPoint.id}, ${formatValue(oldestPoint.value, unit)}. Newest plotted: simulation ${newestPoint.id}, ${formatValue(newestPoint.value, unit)}. Ordered oldest to newest.`
      : `Fewer than two valid non-negative ${title.toLowerCase()} values are available to plot.`;

  return (
    <figure className="trend-card">
      <figcaption className="trend-card-heading">
        <h3>{title}</h3>
        <span>{unit}</span>
      </figcaption>

      {plottedPoints.length < 2 ? (
        <p className="trend-card-empty">
          At least two valid, non-negative values are needed for this trend.
        </p>
      ) : (
        <>
          <svg
            className="trend-svg"
            viewBox={`0 0 ${chartWidth} ${chartHeight}`}
            role="img"
            aria-labelledby={`${title.replaceAll(" ", "-")}-trend-title ${title.replaceAll(" ", "-")}-trend-description`}
          >
            <title id={`${title.replaceAll(" ", "-")}-trend-title`}>
              {title} over recent simulations
            </title>
            <desc id={`${title.replaceAll(" ", "-")}-trend-description`}>
              {summary}
            </desc>

            {[0, 0.5, 1].map((fraction) => {
              const y = chartBottom - fraction * plotHeight;
              const tickValue = axisMaximum * fraction;
              return (
                <g key={fraction}>
                  <line
                    x1={chartLeft}
                    x2={chartRight}
                    y1={y}
                    y2={y}
                    className="trend-gridline"
                  />
                  <text x={chartLeft - 8} y={y + 3} className="trend-tick">
                    {valueFormatter.format(tickValue)}
                  </text>
                </g>
              );
            })}

            {lineSegments.map((segment, index) => (
              <path
                key={index}
                d={segment}
                fill="none"
                stroke={color}
                strokeWidth="2.5"
                strokeLinecap="round"
              />
            ))}

            {plottedPoints.map((point) => (
              <circle
                key={point.id}
                cx={point.x}
                cy={point.y}
                r="4"
                fill="#fff"
                stroke={color}
                strokeWidth="2"
              >
                <title>
                  Simulation {point.id}: {formatValue(point.value, unit)}
                </title>
              </circle>
            ))}

            <text x={chartLeft} y={chartHeight - 8} className="trend-endpoint">
              Oldest #{chronologicalRecords[0].id}
            </text>
            <text
              x={chartRight}
              y={chartHeight - 8}
              textAnchor="end"
              className="trend-endpoint"
            >
              Newest #{chronologicalRecords[chronologicalRecords.length - 1].id}
            </text>
          </svg>

          <div className="trend-legend">
            <span className="trend-legend-mark" style={{ backgroundColor: color }} />
            <span>{title} ({unit}), by simulation ID</span>
          </div>
          <p className="sr-only">{summary}</p>
        </>
      )}
      <p className="trend-data-note">
        Simulated model output; unavailable or negative values are omitted.
      </p>
    </figure>
  );
}
