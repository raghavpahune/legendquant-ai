import { useMemo, useState, type FormEvent } from 'react';
import { PriceChart } from '../components/PriceChart';
import type {
  AdjustmentMode,
  Candle,
  Instrument,
  InstrumentScanItem,
  MultiStockScanItem,
  MultiStockScanPayload,
  MultiStockScanSummary,
} from '../types';

interface MarketScannerPageProps {
  instruments: Instrument[];
  scanResults: InstrumentScanItem[];
  quantScan: MultiStockScanSummary | null;
  candles: Candle[];
  selectedInstrumentId: string;
  busy: boolean;
  onIngestSample: () => Promise<void>;
  onScan: () => Promise<void>;
  onRunQuantScan: (payload: MultiStockScanPayload) => Promise<void>;
  onSelectInstrument: (instrumentId: string) => Promise<void>;
}

function provenanceBadge(provenance: string, isSample: boolean): { label: string; cls: string } {
  if (isSample || provenance === 'synthetic_sample') {
    return { label: 'SYNTHETIC SAMPLE', cls: 'badge-demo' };
  }
  if (provenance === 'broker_feed') {
    return { label: 'BROKER FEED', cls: 'badge-ok' };
  }
  return { label: 'HISTORICAL IMPORT', cls: 'badge-paper' };
}

export function MarketScannerPage({
  instruments,
  scanResults,
  quantScan,
  candles,
  selectedInstrumentId,
  busy,
  onIngestSample,
  onScan,
  onRunQuantScan,
  onSelectInstrument,
}: MarketScannerPageProps) {
  const [timeframe] = useState('1d');
  const [exchangeFilter, setExchangeFilter] = useState<'ALL' | 'NSE' | 'BSE'>('ALL');
  const [provenanceMode, setProvenanceMode] =
    useState<MultiStockScanPayload['provenance_mode']>('real_only');
  const [includeSample, setIncludeSample] = useState(false);
  const [trendCondition, setTrendCondition] =
    useState<MultiStockScanPayload['trend_condition']>('any');
  const [setupType, setSetupType] = useState<MultiStockScanPayload['setup_type']>('any');
  const [minPrice, setMinPrice] = useState('');
  const [maxPrice, setMaxPrice] = useState('');
  const [minVolume, setMinVolume] = useState('');
  const [minMarketCap, setMinMarketCap] = useState('');
  const [minScore, setMinScore] = useState('0');
  const [sortBy, setSortBy] = useState<MultiStockScanPayload['sort_by']>('score');
  const [adjustmentMode, setAdjustmentMode] = useState<AdjustmentMode>('split_bonus');
  const [benchmarkId, setBenchmarkId] = useState('');
  const [selectedQuantItem, setSelectedQuantItem] = useState<MultiStockScanItem | null>(null);

  const selectedInst = instruments.find((i) => i.id === selectedInstrumentId);
  const realBenchmarkOptions = useMemo(
    () => instruments.filter((i) => i.is_sample === 0),
    [instruments],
  );

  const activeQuantDetail = useMemo(() => {
    if (!quantScan?.results.length) return null;
    if (selectedQuantItem) {
      return (
        quantScan.results.find((r) => r.instrument_id === selectedQuantItem.instrument_id) ??
        quantScan.results[0]
      );
    }
    return quantScan.results.find((r) => r.instrument_id === selectedInstrumentId) ?? quantScan.results[0];
  }, [quantScan, selectedQuantItem, selectedInstrumentId]);

  const handleQuantSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const payload: MultiStockScanPayload = {
      timeframe,
      exchanges: exchangeFilter === 'ALL' ? [] : [exchangeFilter],
      provenance_mode: includeSample && provenanceMode === 'real_only' ? 'all' : provenanceMode,
      include_sample: includeSample || provenanceMode === 'synthetic_sample' || provenanceMode === 'all',
      benchmark_instrument_id: benchmarkId || null,
      min_price: minPrice.trim() || null,
      max_price: maxPrice.trim() || null,
      min_volume: minVolume.trim() ? Number(minVolume) : null,
      min_market_cap: minMarketCap.trim() || null,
      trend_condition: trendCondition,
      setup_type: setupType,
      min_score: Number(minScore) || 0,
      sort_by: sortBy,
      adjustment_mode: adjustmentMode,
      save_history: true,
    };
    await onRunQuantScan(payload);
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h2 className="page-title">Market Scanner</h2>
          <p className="page-desc">
            Multi-stock NSE/BSE screener with transparent causal indicator scoring, breakout/pullback detection, and strict provenance separation.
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
        <h3 className="card-title">Multi-Stock Quantitative Screener (NSE / BSE)</h3>
        <form onSubmit={(e) => void handleQuantSubmit(e)}>
          <div className="form-grid">
            <div className="field">
              <label htmlFor="ms-exchange">Exchange</label>
              <select
                id="ms-exchange"
                value={exchangeFilter}
                onChange={(e) => setExchangeFilter(e.target.value as 'ALL' | 'NSE' | 'BSE')}
              >
                <option value="ALL">All Exchanges (NSE &amp; BSE)</option>
                <option value="NSE">NSE Only</option>
                <option value="BSE">BSE Only</option>
              </select>
            </div>
            <div className="field">
              <label htmlFor="ms-provenance">Data Provenance</label>
              <select
                id="ms-provenance"
                value={provenanceMode}
                onChange={(e) =>
                  setProvenanceMode(e.target.value as MultiStockScanPayload['provenance_mode'])
                }
              >
                <option value="real_only">Real Data Only (NSE/BSE)</option>
                <option value="historical_import">Historical CSV Imports Only</option>
                <option value="broker_feed">Broker Feed Only</option>
                <option value="all">All (Real &amp; Sample Separated)</option>
              </select>
            </div>
            <div className="field">
              <label htmlFor="ms-trend">Trend Condition</label>
              <select
                id="ms-trend"
                value={trendCondition}
                onChange={(e) =>
                  setTrendCondition(e.target.value as MultiStockScanPayload['trend_condition'])
                }
              >
                <option value="any">Any Trend State</option>
                <option value="stage2">Stage 2 Uptrend (50 &gt; 150 &gt; 200)</option>
                <option value="uptrend">Uptrend</option>
                <option value="consolidating">Consolidating</option>
                <option value="downtrend">Downtrend</option>
              </select>
            </div>
            <div className="field">
              <label htmlFor="ms-setup">Technical Setup</label>
              <select
                id="ms-setup"
                value={setupType}
                onChange={(e) =>
                  setSetupType(e.target.value as MultiStockScanPayload['setup_type'])
                }
              >
                <option value="any">Any Setup</option>
                <option value="breakout">20-Bar Pivot Breakout</option>
                <option value="pullback">Pullback in Primary Uptrend</option>
              </select>
            </div>
            <div className="field">
              <label htmlFor="ms-min-price">Min Price (₹)</label>
              <input
                id="ms-min-price"
                value={minPrice}
                onChange={(e) => setMinPrice(e.target.value)}
                placeholder="Optional"
              />
            </div>
            <div className="field">
              <label htmlFor="ms-max-price">Max Price (₹)</label>
              <input
                id="ms-max-price"
                value={maxPrice}
                onChange={(e) => setMaxPrice(e.target.value)}
                placeholder="Optional"
              />
            </div>
            <div className="field">
              <label htmlFor="ms-min-vol">Min Volume</label>
              <input
                id="ms-min-vol"
                value={minVolume}
                onChange={(e) => setMinVolume(e.target.value)}
                placeholder="e.g. 50000"
              />
            </div>
            <div className="field">
              <label htmlFor="ms-min-mcap">Min Market Cap (where stored)</label>
              <input
                id="ms-min-mcap"
                value={minMarketCap}
                onChange={(e) => setMinMarketCap(e.target.value)}
                placeholder="Optional (never fabricated)"
              />
            </div>
            <div className="field">
              <label htmlFor="ms-min-score">Min Score (0–100)</label>
              <input
                id="ms-min-score"
                value={minScore}
                onChange={(e) => setMinScore(e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="ms-sort">Rank / Sort By</label>
              <select
                id="ms-sort"
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value as MultiStockScanPayload['sort_by'])}
              >
                <option value="score">Composite Score</option>
                <option value="rs_return">252-Bar Weighted RS Return</option>
                <option value="relative_volume">Relative Volume (20d)</option>
                <option value="change_pct">1-Day % Change</option>
                <option value="close">Latest Close Price</option>
              </select>
            </div>
            <div className="field">
              <label htmlFor="ms-bench">Benchmark Index (Optional)</label>
              <select
                id="ms-bench"
                value={benchmarkId}
                onChange={(e) => setBenchmarkId(e.target.value)}
              >
                <option value="">Peer Universe RS Only</option>
                {realBenchmarkOptions.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.symbol}@{b.exchange}
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label htmlFor="ms-adj-mode">Corporate Action Adjustment</label>
              <select
                id="ms-adj-mode"
                value={adjustmentMode}
                onChange={(e) => setAdjustmentMode(e.target.value as AdjustmentMode)}
              >
                <option value="split_bonus">Split + Bonus Adjusted</option>
                <option value="split_bonus_dividend">Split + Bonus + Dividend</option>
                <option value="unadjusted">Unadjusted (Raw Series)</option>
              </select>
            </div>
          </div>

          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
            <label className="checkbox-row">
              <input
                type="checkbox"
                checked={includeSample}
                onChange={(e) => setIncludeSample(e.target.checked)}
              />
              Include synthetic sample instrument (explicitly flagged non-real)
            </label>
            <button type="submit" className="btn btn-primary" disabled={busy}>
              Run Multi-Stock Scan
            </button>
          </div>
        </form>

        {quantScan && (
          <div style={{ marginTop: 16 }}>
            <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', marginBottom: 10, fontSize: 13 }}>
              <span className="badge badge-muted num">Scanned: {quantScan.scanned_instruments}</span>
              <span className="badge badge-ok num">Matched: {quantScan.matched_instruments}</span>
              {quantScan.excluded_missing_market_cap > 0 && (
                <span className="badge badge-warn num">
                  Excluded (missing market cap): {quantScan.excluded_missing_market_cap}
                </span>
              )}
              {quantScan.benchmark_symbol && (
                <span className="badge badge-paper">Benchmark: {quantScan.benchmark_symbol}</span>
              )}
              {quantScan.adjustment_mode && (
                <span className="badge badge-muted">Series: {quantScan.adjustment_mode}</span>
              )}
            </div>

            {quantScan.warnings && quantScan.warnings.length > 0 && (
              <div className="banner banner-warn">
                <strong>Source / Adjustment Diagnostics:</strong>{' '}
                {quantScan.warnings.slice(0, 4).join(' · ')}
              </div>
            )}

            {quantScan.results.length === 0 ? (
              <p className="muted" style={{ margin: 0 }}>
                No persisted NSE/BSE instruments matched these scanner criteria. Ingest NSE/BSE historical data in Data Manager or broaden filters.
              </p>
            ) : (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Rank</th>
                      <th>Symbol</th>
                      <th>Provenance</th>
                      <th>Close / 1d%</th>
                      <th>Vol / RelVol</th>
                      <th>SMA 50 / 150 / 200</th>
                      <th>RSI(14)</th>
                      <th>RS Rank</th>
                      <th>Trend &amp; Setup</th>
                      <th>Score</th>
                      <th>Detail</th>
                    </tr>
                  </thead>
                  <tbody>
                    {quantScan.results.map((item) => {
                      const prov = provenanceBadge(item.provenance, item.is_sample);
                      return (
                        <tr key={item.instrument_id}>
                          <td className="num"><strong>#{item.rank}</strong></td>
                          <td>
                            <strong>{item.symbol}@{item.exchange}</strong>
                            <div className="muted" style={{ fontSize: 11 }}>
                              {item.sector ?? 'No sector'} · {item.bar_count} bars
                            </div>
                          </td>
                          <td>
                            <span className={`badge ${prov.cls}`}>{prov.label}</span>
                          </td>
                          <td className="num">
                            {item.latest_close ?? '—'}
                            {item.change_pct !== null && (
                              <div className={Number(item.change_pct) >= 0 ? 'positive' : 'negative'} style={{ fontSize: 11 }}>
                                {Number(item.change_pct) >= 0 ? '+' : ''}
                                {item.change_pct}%
                              </div>
                            )}
                          </td>
                          <td className="num">
                            {item.latest_volume ?? '—'}
                            <div className="muted" style={{ fontSize: 11 }}>
                              {item.relative_volume ? `${item.relative_volume}x` : 'RelVol N/A'}
                            </div>
                          </td>
                          <td className="num" style={{ fontSize: 12 }}>
                            {[item.sma_50 ?? '—', item.sma_150 ?? '—', item.sma_200 ?? '—'].join(' / ')}
                          </td>
                          <td className="num">{item.rsi_14 ?? '—'}</td>
                          <td className="num">{item.universe_rs_rank ?? '—'}</td>
                          <td>
                            <div>{item.trend_state}</div>
                            <div style={{ display: 'flex', gap: 4, marginTop: 4, flexWrap: 'wrap' }}>
                              {item.breakout_detected && <span className="badge badge-ok">Breakout</span>}
                              {item.pullback_detected && <span className="badge badge-warn">Pullback</span>}
                            </div>
                          </td>
                          <td className="num">
                            <strong>{item.score}</strong>
                            <span className="muted" style={{ fontSize: 11 }}>/{item.max_available_score || 100}</span>
                          </td>
                          <td>
                            <button
                              type="button"
                              className="btn btn-secondary"
                              onClick={() => {
                                setSelectedQuantItem(item);
                                void onSelectInstrument(item.instrument_id);
                              }}
                            >
                              Inspect Detail
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </div>

      {activeQuantDetail && (
        <div className="card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10, marginBottom: 12 }}>
            <div>
              <h3 className="card-title" style={{ marginBottom: 2 }}>
                Stock Research Detail — {activeQuantDetail.symbol}@{activeQuantDetail.exchange}
              </h3>
              <p className="muted" style={{ margin: 0, fontSize: 12 }}>
                Range: {activeQuantDetail.earliest_bar_date ?? '—'} to {activeQuantDetail.latest_bar_date ?? '—'} ·
                Market Cap: {activeQuantDetail.market_cap ? `₹ ${activeQuantDetail.market_cap}` : 'Unavailable'} ·
                ATR(14): {activeQuantDetail.atr_14 ?? '—'}
              </p>
            </div>
            <span className={`badge ${provenanceBadge(activeQuantDetail.provenance, activeQuantDetail.is_sample).cls}`}>
              {provenanceBadge(activeQuantDetail.provenance, activeQuantDetail.is_sample).label}
            </span>
          </div>

          <h4 style={{ margin: '0 0 8px', fontSize: 14 }}>
            Ranking Explanation ({activeQuantDetail.score} pts scored / {activeQuantDetail.max_available_score} available evidence)
          </h4>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Factor</th>
                  <th>Status</th>
                  <th>Points</th>
                  <th>Explanation</th>
                </tr>
              </thead>
              <tbody>
                {activeQuantDetail.score_reasons.map((sr) => (
                  <tr key={sr.factor}>
                    <td><strong>{sr.factor}</strong></td>
                    <td>
                      <span
                        className={`badge ${
                          sr.status === 'PASS'
                            ? 'badge-ok'
                            : sr.status === 'UNAVAILABLE_DATA'
                              ? 'badge-warn'
                              : 'badge-bad'
                        }`}
                      >
                        {sr.status}
                      </span>
                    </td>
                    <td className="num">{sr.points} / {sr.max_points}</td>
                    <td>{sr.detail}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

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
