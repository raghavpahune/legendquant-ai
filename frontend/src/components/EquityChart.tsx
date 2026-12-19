import type { EquityPoint } from '../types';

interface EquityChartProps {
  points: EquityPoint[];
  title?: string;
}

export function EquityChart({ points, title = 'Portfolio Equity Curve' }: EquityChartProps) {
  if (points.length === 0) {
    return (
      <p className="muted" style={{ fontSize: 14 }}>
        Run a quantitative backtest to plot the portfolio equity curve against benchmark performance.
      </p>
    );
  }

  const equities = points.map((p) => Number(p.equity));
  const benchVals = points
    .map((p) => (p.benchmark_equity !== null ? Number(p.benchmark_equity) : null))
    .filter((v): v is number => v !== null);
  const allVals = [...equities, ...benchVals];
  const minVal = Math.min(...allVals);
  const maxVal = Math.max(...allVals);
  const pad = maxVal === minVal ? Math.max(1000, minVal * 0.02) : (maxVal - minVal) * 0.08;
  const lo = minVal - pad;
  const hi = maxVal + pad;

  const width = 760;
  const height = 230;
  const left = 72;
  const right = 18;
  const top = 16;
  const bottom = 28;
  const innerW = width - left - right;
  const innerH = height - top - bottom;

  const xAt = (idx: number) =>
    points.length <= 1 ? left + innerW / 2 : left + (idx / (points.length - 1)) * innerW;
  const yAt = (val: number) => top + ((hi - val) / (hi - lo)) * innerH;

  const eqPath = points
    .map((p, idx) => `${xAt(idx).toFixed(1)},${yAt(Number(p.equity)).toFixed(1)}`)
    .join(' ');

  const benchPath = points
    .map((p, idx) =>
      p.benchmark_equity !== null
        ? `${xAt(idx).toFixed(1)},${yAt(Number(p.benchmark_equity)).toFixed(1)}`
        : null,
    )
    .filter((s): s is string => s !== null)
    .join(' ');

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 8, fontSize: 13 }}>
        <strong>{title}</strong>
        <span className="muted">
          Strategy Equity (blue){benchVals.length >= 2 ? ' · Normalized Benchmark (amber)' : ''} · {points.length} bars
        </span>
      </div>
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="chart-frame"
        role="img"
        aria-label={`${title} chart`}
      >
        <line x1={left} y1={top} x2={left} y2={height - bottom} stroke="var(--chart-axis)" />
        <line
          x1={left}
          y1={height - bottom}
          x2={width - right}
          y2={height - bottom}
          stroke="var(--chart-axis)"
        />
        <text x={8} y={top + 10} fontSize={11} fill="var(--chart-text)">
          {hi.toFixed(0)}
        </text>
        <text x={8} y={height - bottom} fontSize={11} fill="var(--chart-text)">
          {lo.toFixed(0)}
        </text>
        <text x={left} y={height - 8} fontSize={11} fill="var(--chart-text)">
          {points[0].bar_date}
        </text>
        <text x={width - right - 74} y={height - 8} fontSize={11} fill="var(--chart-text)">
          {points[points.length - 1].bar_date}
        </text>
        {benchVals.length >= 2 && (
          <polyline
            fill="none"
            stroke="var(--chart-sma)"
            strokeWidth={1.8}
            strokeDasharray="5 3"
            points={benchPath}
          />
        )}
        <polyline fill="none" stroke="var(--chart-line)" strokeWidth={2.2} points={eqPath} />
      </svg>
    </div>
  );
}
