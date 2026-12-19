import type { Candle } from '../types';

interface PriceChartProps {
  candles: Candle[];
  symbol: string;
}

export function PriceChart({ candles, symbol }: PriceChartProps) {
  if (candles.length === 0) {
    return (
      <p className="muted" style={{ fontSize: 14 }}>
        No candles stored yet. Ingest market data or the sample CSV to inspect price history.
      </p>
    );
  }

  const closes = candles.map((c) => Number(c.close));
  const minVal = Math.min(...closes);
  const maxVal = Math.max(...closes);
  const pad = maxVal === minVal ? 1 : (maxVal - minVal) * 0.1;
  const lo = minVal - pad;
  const hi = maxVal + pad;

  const width = 760;
  const height = 220;
  const left = 54;
  const right = 18;
  const top = 16;
  const bottom = 28;
  const innerW = width - left - right;
  const innerH = height - top - bottom;

  const xAt = (idx: number) =>
    candles.length <= 1 ? left + innerW / 2 : left + (idx / (candles.length - 1)) * innerW;
  const yAt = (val: number) => top + ((hi - val) / (hi - lo)) * innerH;

  const closePoints = closes.map((val, idx) => `${xAt(idx).toFixed(1)},${yAt(val).toFixed(1)}`).join(' ');

  // 10-bar simple moving average matching backend sample_sma.py
  const smaPoints: string[] = [];
  for (let i = 9; i < closes.length; i += 1) {
    const window = closes.slice(i - 9, i + 1);
    const avg = window.reduce((acc, v) => acc + v, 0) / 10;
    smaPoints.push(`${xAt(i).toFixed(1)},${yAt(avg).toFixed(1)}`);
  }

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 8, fontSize: 13 }}>
        <strong>{symbol} Close vs SMA(10)</strong>
        <span className="muted">
          Close (blue) · SMA-10 (amber) · {candles.length} bars
        </span>
      </div>
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="chart-frame"
        role="img"
        aria-label={`${symbol} closing price chart`}
      >
        <line x1={left} y1={top} x2={left} y2={height - bottom} stroke="var(--chart-axis)" />
        <line x1={left} y1={height - bottom} x2={width - right} y2={height - bottom} stroke="var(--chart-axis)" />
        <text x={8} y={top + 10} fontSize={11} fill="var(--chart-text)">
          {hi.toFixed(2)}
        </text>
        <text x={8} y={height - bottom} fontSize={11} fill="var(--chart-text)">
          {lo.toFixed(2)}
        </text>
        <polyline fill="none" stroke="var(--chart-line)" strokeWidth={2} points={closePoints} />
        {smaPoints.length > 1 && (
          <polyline fill="none" stroke="var(--chart-sma)" strokeWidth={2} strokeDasharray="5 3" points={smaPoints.join(' ')} />
        )}
      </svg>
    </div>
  );
}
