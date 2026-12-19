import { useState } from 'react';
import { PriceChart } from '../components/PriceChart';
import type { Candle, Instrument, InstrumentScanItem } from '../types';

interface MarketScannerPageProps {
  instruments: Instrument[];
  scanResults: InstrumentScanItem[];
  candles: Candle[];
  selectedInstrumentId: string;
  busy: boolean;
  onIngestSample: () => Promise<void>;
  onScan: () => Promise<void>;
  onSelectInstrument: (instrumentId: string) => Promise<void>;
}

export function MarketScannerPage({
  instruments,
  scanResults,
  candles,
  selectedInstrumentId,
  busy,
  onIngestSample,
  onScan,
  onSelectInstrument,
}: MarketScannerPageProps) {
  const [timeframe] = useState('1d');
  const selectedInst = instruments.find((i) => i.id === selectedInstrumentId);

  return (
    <div>
      <div className="page-header">
        <div>
          <h2 className="page-title">Market Scanner</h2>
          <p className="page-desc">
            Ingest labelled sample market data, inspect data quality, and scan persisted instruments with the SMA/volume rule.
          </p>
        </div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <button
            type="button"
            className="btn btn-secondary"
            disabled={busy}
            onClick={() => void onIngestSample()}
          >
            Ingest Sample CSV (LQDEMO)
          </button>
          <button
            type="button"
            className="btn btn-primary"
            disabled={busy}
            onClick={() => void onScan()}
          >
            Scan Instruments ({timeframe})
          </button>
        </div>
      </div>

      <div className="card">
        <h3 className="card-title">Scanner Results ({scanResults.length})</h3>
        {scanResults.length === 0 ? (
          <p className="muted" style={{ margin: 0 }}>
            Click &quot;Ingest Sample CSV&quot; and &quot;Scan Instruments&quot; to inspect stored candles.
          </p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Symbol</th>
                  <th>Provenance</th>
                  <th>Bars</th>
                  <th>Latest Close</th>
                  <th>SMA(10)</th>
                  <th>Latest Vol / Avg</th>
                  <th>Signal</th>
                  <th>Issues</th>
                  <th>Inspect</th>
                </tr>
              </thead>
              <tbody>
                {scanResults.map((item) => (
                  <tr key={item.instrument_id}>
                    <td><strong>{item.symbol}@{item.exchange}</strong></td>
                    <td>
                      <span className={`badge ${item.is_sample ? 'badge-demo' : 'badge-muted'}`}>
                        {item.provenance}
                      </span>
                    </td>
                    <td className="num">{item.bar_count}</td>
                    <td className="num">{item.latest_close ?? '—'}</td>
                    <td className="num">{item.sma_value ?? '—'}</td>
                    <td className="num">{item.latest_volume ?? '—'} / {item.avg_volume ?? '—'}</td>
                    <td>
                      {item.bullish_signal ? (
                        <span className="badge badge-ok">Bullish Cross</span>
                      ) : item.exit_signal ? (
                        <span className="badge badge-bad">Below SMA</span>
                      ) : (
                        <span className="badge badge-muted">Neutral</span>
                      )}
                    </td>
                    <td>{item.data_issues.length === 0 ? 'Clean' : item.data_issues.join('; ')}</td>
                    <td>
                      <button
                        type="button"
                        className="btn btn-secondary"
                        onClick={() => void onSelectInstrument(item.instrument_id)}
                      >
                        {item.instrument_id === selectedInstrumentId ? 'Viewing' : 'View Bars'}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {selectedInst && (
        <div className="card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
            <h3 className="card-title" style={{ margin: 0 }}>
              Persisted Candles — {selectedInst.symbol}@{selectedInst.exchange}
            </h3>
            {selectedInst.is_sample === 1 && (
              <span className="badge badge-demo">SYNTHETIC SAMPLE DATA</span>
            )}
          </div>
          <PriceChart candles={candles} symbol={selectedInst.symbol} />
          {candles.length > 0 && (
            <div className="table-wrap" style={{ marginTop: 14, maxHeight: 260, overflowY: 'auto' }}>
              <table>
                <thead>
                  <tr>
                    <th>Bar Time (UTC)</th>
                    <th>Open</th>
                    <th>High</th>
                    <th>Low</th>
                    <th>Close</th>
                    <th>Volume</th>
                    <th>Quality</th>
                  </tr>
                </thead>
                <tbody>
                  {candles.slice(-12).reverse().map((c) => (
                    <tr key={c.id}>
                      <td className="mono" style={{ fontSize: 12 }}>{c.bar_time}</td>
                      <td className="num">{c.open}</td>
                      <td className="num">{c.high}</td>
                      <td className="num">{c.low}</td>
                      <td className="num">{c.close}</td>
                      <td className="num">{c.volume}</td>
                      <td><span className="badge badge-ok">{c.quality_status}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
