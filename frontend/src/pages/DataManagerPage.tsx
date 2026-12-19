import { useMemo, useState, type FormEvent } from 'react';
import type {
  CorporateActionItem,
  HistoricalIngestPayload,
  HistoricalIngestResult,
  IngestionLogItem,
  Instrument,
  InstrumentCoverageItem,
  ProviderStatusItem,
} from '../types';

type DataManagerTab = 'ingest' | 'providers' | 'coverage';

interface DataManagerPageProps {
  providers: ProviderStatusItem[];
  coverage: InstrumentCoverageItem[];
  logs: IngestionLogItem[];
  instruments: Instrument[];
  lastIngest: HistoricalIngestResult | null;
  busy: boolean;
  onRefresh: () => Promise<void>;
  onIngestHistorical: (payload: HistoricalIngestPayload) => Promise<HistoricalIngestResult>;
  onLoadCorporateActions: (instrumentId: string) => Promise<CorporateActionItem[]>;
}

function formatIsoDate(value: string | null): string {
  if (!value) return '—';
  return value.slice(0, 10);
}

function formatUtcTimestamp(value: string | null): string {
  if (!value) return '—';
  return value.replace('T', ' ').slice(0, 19);
}

function badgeClassForStatus(status: string | null): string {
  switch (status) {
    case 'healthy':
    case 'success':
      return 'badge-ok';
    case 'partial':
    case 'degraded':
      return 'badge-warn';
    case 'failed':
    case 'rejected':
    case 'unreachable':
      return 'badge-bad';
    default:
      return 'badge-muted';
  }
}

function provenanceBadge(provenance: string, isSample: boolean): { label: string; cls: string } {
  if (isSample || provenance === 'synthetic_sample') {
    return { label: 'SYNTHETIC SAMPLE (NON-REAL)', cls: 'badge-demo' };
  }
  if (provenance === 'broker_feed') {
    return { label: 'BROKER FEED', cls: 'badge-ok' };
  }
  return { label: 'HISTORICAL IMPORT', cls: 'badge-paper' };
}

export function DataManagerPage({
  providers,
  coverage,
  logs,
  instruments,
  lastIngest,
  busy,
  onRefresh,
  onIngestHistorical,
  onLoadCorporateActions,
}: DataManagerPageProps) {
  const [subTab, setSubTab] = useState<DataManagerTab>('ingest');

  // Ingestion form state
  const [provider, setProvider] = useState<HistoricalIngestPayload['provider']>('historical_csv');
  const [symbol, setSymbol] = useState('RELIANCE');
  const [exchange, setExchange] = useState<'NSE' | 'BSE'>('NSE');
  const [timeframe, setTimeframe] = useState('1d');
  const [startDate, setStartDate] = useState('2024-01-01');
  const [endDate, setEndDate] = useState('2024-12-31');
  const [csvPath, setCsvPath] = useState('');
  const [corpActionsPath, setCorpActionsPath] = useState('');
  const [providerSymbol, setProviderSymbol] = useState('');
  const [providerToken, setProviderToken] = useState('');
  const [isin, setIsin] = useState('');
  const [sector, setSector] = useState('');
  const [allowMissingSessions, setAllowMissingSessions] = useState(false);
  const [preventDuplicateRange, setPreventDuplicateRange] = useState(true);
  const [localGuardError, setLocalGuardError] = useState<string | null>(null);

  // Filters & inspection state
  const [logStatusFilter, setLogStatusFilter] = useState<string>('all');
  const [logProviderFilter, setLogProviderFilter] = useState<string>('all');
  const [logSymbolFilter, setLogSymbolFilter] = useState<string>('');
  const [coverageFilter, setCoverageFilter] = useState<'all' | 'real' | 'synthetic'>('all');
  const [expandedMissingKey, setExpandedMissingKey] = useState<string | null>(null);
  const [selectedCorpInst, setSelectedCorpInst] = useState<{
    symbol: string;
    exchange: string;
    items: CorporateActionItem[];
  } | null>(null);

  const selectedProviderMeta = useMemo(
    () => providers.find((p) => p.provider === provider) ?? null,
    [providers, provider],
  );
  const supportedTimeframes = selectedProviderMeta?.capabilities.supported_timeframes ?? ['1d'];
  const realInstruments = useMemo(
    () => instruments.filter((inst) => inst.is_sample === 0),
    [instruments],
  );

  // Detect overlap against existing persisted candles for duplicate protection
  const normalizedCleanSymbol = symbol.trim().toUpperCase().replace(/\.(NS|BO)$/i, '').replace(/^(NSE|BSE):/i, '');
  const existingCoverageMatch = useMemo(
    () =>
      coverage.find(
        (c) =>
          !c.is_sample &&
          c.symbol === normalizedCleanSymbol &&
          c.exchange === exchange &&
          c.timeframe === timeframe &&
          c.candle_count > 0,
      ) ?? null,
    [coverage, normalizedCleanSymbol, exchange, timeframe],
  );

  const rangeOverlaps = useMemo(() => {
    if (!existingCoverageMatch?.earliest_bar_time || !existingCoverageMatch?.latest_bar_time) {
      return false;
    }
    const existStart = existingCoverageMatch.earliest_bar_time.slice(0, 10);
    const existEnd = existingCoverageMatch.latest_bar_time.slice(0, 10);
    const reqStart = startDate || existStart;
    const reqEnd = endDate || existEnd;
    return reqStart <= existEnd && reqEnd >= existStart;
  }, [existingCoverageMatch, startDate, endDate]);

  const filteredLogs = useMemo(() => {
    const cleanFilterSym = logSymbolFilter.trim().toUpperCase();
    return logs.filter((entry) => {
      if (logStatusFilter !== 'all' && entry.status !== logStatusFilter) return false;
      if (logProviderFilter !== 'all' && entry.provider !== logProviderFilter) return false;
      if (cleanFilterSym && !entry.symbol.includes(cleanFilterSym)) return false;
      return true;
    });
  }, [logs, logStatusFilter, logProviderFilter, logSymbolFilter]);

  const filteredCoverage = useMemo(() => {
    return coverage.filter((item) => {
      if (coverageFilter === 'real') return !item.is_sample;
      if (coverageFilter === 'synthetic') return item.is_sample;
      return true;
    });
  }, [coverage, coverageFilter]);

  const coverageStats = useMemo(() => {
    const realRows = coverage.filter((c) => !c.is_sample);
    const synthRows = coverage.filter((c) => c.is_sample);
    return {
      realInstruments: new Set(realRows.map((c) => c.instrument_id)).size,
      syntheticInstruments: new Set(synthRows.map((c) => c.instrument_id)).size,
      realCandles: realRows.reduce((acc, c) => acc + c.candle_count, 0),
      missingSessions: coverage.reduce((acc, c) => acc + c.missing_sessions_count, 0),
      duplicatesSkipped: coverage.reduce((acc, c) => acc + c.duplicate_records_count, 0),
      invalidOhlcv: coverage.reduce((acc, c) => acc + c.invalid_ohlcv_count, 0),
    };
  }, [coverage]);

  const providerHealthStats = useMemo(() => {
    return {
      total: providers.length,
      configured: providers.filter((p) => p.configured).length,
      healthy: providers.filter((p) => p.healthy).length,
      failedRuns: providers.reduce((acc, p) => acc + p.recent_failure_count, 0),
    };
  }, [providers]);

  const handleSelectExistingInstrument = (instId: string) => {
    const found = realInstruments.find((i) => i.id === instId);
    if (!found) return;
    setSymbol(found.symbol);
    setExchange(found.exchange === 'BSE' ? 'BSE' : 'NSE');
    setIsin(found.isin ?? '');
    setSector(found.sector ?? '');
    setLocalGuardError(null);
  };

  const handleProviderChange = (nextProvider: HistoricalIngestPayload['provider']) => {
    setProvider(nextProvider);
    setLocalGuardError(null);
    const nextMeta = providers.find((p) => p.provider === nextProvider);
    const allowed = nextMeta?.capabilities.supported_timeframes ?? ['1d'];
    if (!allowed.includes(timeframe)) {
      setTimeframe(allowed[0] ?? '1d');
    }
  };

  const handleSubmitIngest = async (e: FormEvent) => {
    e.preventDefault();
    setLocalGuardError(null);
    if (!symbol.trim()) {
      setLocalGuardError('Enter an NSE or BSE instrument symbol.');
      return;
    }
    if (preventDuplicateRange && rangeOverlaps && existingCoverageMatch) {
      setLocalGuardError(
        `Duplicate guard active: ${existingCoverageMatch.symbol}@${existingCoverageMatch.exchange} (${existingCoverageMatch.timeframe}) already stores ${formatIsoDate(existingCoverageMatch.earliest_bar_time)} to ${formatIsoDate(existingCoverageMatch.latest_bar_time)}. Adjust the date range or uncheck duplicate prevention to run idempotent backfill.`,
      );
      return;
    }
    const payload: HistoricalIngestPayload = {
      provider,
      symbol: symbol.trim(),
      exchange,
      timeframe,
      start_date: startDate || null,
      end_date: endDate || null,
      csv_path: provider === 'historical_csv' ? csvPath.trim() || null : null,
      corporate_actions_path:
        provider === 'historical_csv' && corpActionsPath.trim() ? corpActionsPath.trim() : null,
      provider_symbol: providerSymbol.trim() || null,
      provider_token: providerToken.trim() || null,
      isin: isin.trim() || null,
      sector: sector.trim() || null,
      allow_missing_sessions: allowMissingSessions,
      prevent_duplicate_range: preventDuplicateRange,
    };
    try {
      await onIngestHistorical(payload);
    } catch {
      // Error banner & failed ingestion log refresh are handled cleanly in App
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h2 className="page-title">Historical Data Manager &amp; Provider Health</h2>
          <p className="page-desc">
            Ingest NSE/BSE historical OHLCV data cleanly, monitor provider readiness without exposing secrets, and audit coverage, gaps, duplicates, and provenance.
          </p>
        </div>
        <button
          type="button"
          className="btn btn-secondary"
          disabled={busy}
          onClick={() => void onRefresh()}
        >
          Refresh Data Status
        </button>
      </div>

      <div className="subtab-bar" role="tablist" aria-label="Data Manager views">
        <button
          type="button"
          role="tab"
          aria-selected={subTab === 'ingest'}
          className={`subtab-btn ${subTab === 'ingest' ? 'active' : ''}`}
          onClick={() => setSubTab('ingest')}
        >
          Historical Ingestion &amp; Logs
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={subTab === 'providers'}
          className={`subtab-btn ${subTab === 'providers' ? 'active' : ''}`}
          onClick={() => setSubTab('providers')}
        >
          Provider Health ({providerHealthStats.healthy}/{providerHealthStats.total} Ready)
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={subTab === 'coverage'}
          className={`subtab-btn ${subTab === 'coverage' ? 'active' : ''}`}
          onClick={() => setSubTab('coverage')}
        >
          Data Coverage &amp; Quality ({coverage.length})
        </button>
      </div>

      {subTab === 'ingest' && (
        <div>
          <div className="card">
            <h3 className="card-title">Start Historical Data Ingestion</h3>

            {provider === 'mock' && (
              <div className="banner banner-warn">
                <strong>Test Fixture Provider Selected:</strong> <code>mock</code> only reads in-memory test series and is never substituted during live/historical outages.
              </div>
            )}

            {selectedProviderMeta && !selectedProviderMeta.configured && (
              <div className="banner banner-warn">
                <strong>{selectedProviderMeta.capabilities.display_name}</strong> is unconfigured on the server. Configure its credentials in the server <code>.env</code> file before running live historical backfill; unconfigured requests fail closed (HTTP 503).
              </div>
            )}

            {localGuardError && (
              <div className="banner banner-error" role="alert">
                {localGuardError}
              </div>
            )}

            <form onSubmit={(e) => void handleSubmitIngest(e)}>
              <div className="form-grid">
                <div className="field">
                  <label htmlFor="dm-provider">Market-Data Provider</label>
                  <select
                    id="dm-provider"
                    value={provider}
                    onChange={(e) =>
                      handleProviderChange(e.target.value as HistoricalIngestPayload['provider'])
                    }
                  >
                    <option value="historical_csv">Licensed Historical CSV (historical_csv)</option>
                    <option value="kite_connect">Zerodha Kite Connect (kite_connect)</option>
                    <option value="upstox">Upstox API v3 (upstox)</option>
                    <option value="angel_one">Angel One SmartAPI (angel_one)</option>
                    <option value="mock">Mock Provider — Testing Only (mock)</option>
                  </select>
                </div>

                <div className="field">
                  <label htmlFor="dm-existing-inst">Pre-fill Existing NSE/BSE Instrument</label>
                  <select
                    id="dm-existing-inst"
                    defaultValue=""
                    onChange={(e) => handleSelectExistingInstrument(e.target.value)}
                  >
                    <option value="">Custom / New NSE or BSE Symbol</option>
                    {realInstruments.map((inst) => (
                      <option key={inst.id} value={inst.id}>
                        {inst.symbol}@{inst.exchange} ({inst.provenance})
                      </option>
                    ))}
                  </select>
                </div>

                <div className="field">
                  <label htmlFor="dm-symbol">Instrument Symbol</label>
                  <input
                    id="dm-symbol"
                    value={symbol}
                    onChange={(e) => {
                      setSymbol(e.target.value);
                      setLocalGuardError(null);
                    }}
                    placeholder="e.g. RELIANCE, TCS, 500325"
                    required
                  />
                </div>

                <div className="field">
                  <label htmlFor="dm-exchange">Exchange</label>
                  <select
                    id="dm-exchange"
                    value={exchange}
                    onChange={(e) => setExchange(e.target.value as 'NSE' | 'BSE')}
                  >
                    <option value="NSE">NSE (National Stock Exchange)</option>
                    <option value="BSE">BSE (Bombay Stock Exchange)</option>
                  </select>
                </div>

                <div className="field">
                  <label htmlFor="dm-timeframe">Timeframe / Interval</label>
                  <select
                    id="dm-timeframe"
                    value={timeframe}
                    onChange={(e) => setTimeframe(e.target.value)}
                  >
                    {supportedTimeframes.map((tf) => (
                      <option key={tf} value={tf}>
                        {tf}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="field">
                  <label htmlFor="dm-start-date">Start Date</label>
                  <input
                    id="dm-start-date"
                    type="date"
                    value={startDate}
                    onChange={(e) => {
                      setStartDate(e.target.value);
                      setLocalGuardError(null);
                    }}
                  />
                </div>

                <div className="field">
                  <label htmlFor="dm-end-date">End Date</label>
                  <input
                    id="dm-end-date"
                    type="date"
                    value={endDate}
                    onChange={(e) => {
                      setEndDate(e.target.value);
                      setLocalGuardError(null);
                    }}
                  />
                </div>

                {provider === 'historical_csv' && (
                  <>
                    <div className="field">
                      <label htmlFor="dm-csv-path">CSV File Path (inside HISTORICAL_DATA_DIR)</label>
                      <input
                        id="dm-csv-path"
                        value={csvPath}
                        onChange={(e) => setCsvPath(e.target.value)}
                        placeholder="e.g. nse/RELIANCE.csv"
                      />
                    </div>
                    <div className="field">
                      <label htmlFor="dm-corp-path">Corporate Actions CSV Path (Optional)</label>
                      <input
                        id="dm-corp-path"
                        value={corpActionsPath}
                        onChange={(e) => setCorpActionsPath(e.target.value)}
                        placeholder="e.g. corp/RELIANCE_actions.csv"
                      />
                    </div>
                  </>
                )}

                {provider !== 'historical_csv' && (
                  <>
                    <div className="field">
                      <label htmlFor="dm-provider-symbol">Provider Symbol (Optional / Mapped)</label>
                      <input
                        id="dm-provider-symbol"
                        value={providerSymbol}
                        onChange={(e) => setProviderSymbol(e.target.value)}
                        placeholder="e.g. NSE_EQ|INE002A01018"
                      />
                    </div>
                    <div className="field">
                      <label htmlFor="dm-provider-token">Provider Token (Optional / Mapped)</label>
                      <input
                        id="dm-provider-token"
                        value={providerToken}
                        onChange={(e) => setProviderToken(e.target.value)}
                        placeholder="e.g. 738561 (Kite/Angel)"
                      />
                    </div>
                  </>
                )}

                <div className="field">
                  <label htmlFor="dm-isin">ISIN (Optional)</label>
                  <input
                    id="dm-isin"
                    value={isin}
                    onChange={(e) => setIsin(e.target.value)}
                    placeholder="e.g. INE002A01018"
                  />
                </div>

                <div className="field">
                  <label htmlFor="dm-sector">Sector (Optional)</label>
                  <input
                    id="dm-sector"
                    value={sector}
                    onChange={(e) => setSector(e.target.value)}
                    placeholder="e.g. Information Technology"
                  />
                </div>
              </div>

              {existingCoverageMatch && (
                <div className="banner banner-warn" style={{ marginBottom: 12 }}>
                  Existing stored data for <strong>{existingCoverageMatch.symbol}@{existingCoverageMatch.exchange} ({existingCoverageMatch.timeframe})</strong>:{' '}
                  <span className="num">
                    {existingCoverageMatch.candle_count} candles ({formatIsoDate(existingCoverageMatch.earliest_bar_time)} to {formatIsoDate(existingCoverageMatch.latest_bar_time)})
                  </span>
                  {rangeOverlaps && preventDuplicateRange
                    ? ' — Selected window overlaps stored dates and will be blocked unless duplicate prevention is disabled.'
                    : ''}
                </div>
              )}

              <div style={{ display: 'flex', flexDirection: 'column', gap: 8, marginBottom: 14 }}>
                <label className="checkbox-row">
                  <input
                    type="checkbox"
                    checked={preventDuplicateRange}
                    onChange={(e) => {
                      setPreventDuplicateRange(e.target.checked);
                      setLocalGuardError(null);
                    }}
                  />
                  Prevent accidental duplicate/overlapping date range ingestion
                </label>
                <label className="checkbox-row">
                  <input
                    type="checkbox"
                    checked={allowMissingSessions}
                    onChange={(e) => setAllowMissingSessions(e.target.checked)}
                  />
                  Allow missing exchange sessions (marks job status as partial instead of rejecting)
                </label>
              </div>

              <button type="submit" className="btn btn-primary" disabled={busy}>
                {busy ? 'Ingesting Historical Data...' : 'Run Historical Ingestion'}
              </button>
            </form>
          </div>

          {lastIngest && (
            <div
              className={`banner ${lastIngest.status === 'partial' ? 'banner-warn' : 'banner-ok'}`}
              role="status"
            >
              <strong>
                Last Ingestion ({lastIngest.status.toUpperCase()} · {lastIngest.provider}):
              </strong>{' '}
              {lastIngest.instrument.symbol}@{lastIngest.instrument.exchange} — fetched{' '}
              <span className="num">{lastIngest.candles_fetched}</span>, inserted{' '}
              <span className="num">{lastIngest.candles_inserted}</span>, skipped duplicate{' '}
              <span className="num">{lastIngest.candles_skipped_duplicate}</span>, corporate actions inserted{' '}
              <span className="num">{lastIngest.corporate_actions_inserted}</span>, total stored{' '}
              <span className="num">{lastIngest.total_candles}</span>.
              {lastIngest.missing_sessions.length > 0 && (
                <span>
                  {' '}
                  Missing sessions ({lastIngest.missing_sessions.length}):{' '}
                  {lastIngest.missing_sessions.slice(0, 5).join(', ')}
                </span>
              )}
            </div>
          )}

          <div className="card">
            <div
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                flexWrap: 'wrap',
                gap: 10,
                marginBottom: 12,
              }}
            >
              <h3 className="card-title" style={{ margin: 0 }}>
                Ingestion Jobs &amp; Error Logs ({filteredLogs.length} / {logs.length})
              </h3>
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                <select
                  aria-label="Filter logs by status"
                  className="control-select"
                  value={logStatusFilter}
                  onChange={(e) => setLogStatusFilter(e.target.value)}
                >
                  <option value="all">All Statuses</option>
                  <option value="success">Success</option>
                  <option value="partial">Partial</option>
                  <option value="rejected">Rejected</option>
                  <option value="failed">Failed</option>
                </select>
                <select
                  aria-label="Filter logs by provider"
                  className="control-select"
                  value={logProviderFilter}
                  onChange={(e) => setLogProviderFilter(e.target.value)}
                >
                  <option value="all">All Providers</option>
                  {providers.map((p) => (
                    <option key={p.provider} value={p.provider}>
                      {p.provider}
                    </option>
                  ))}
                </select>
                <input
                  aria-label="Filter logs by symbol"
                  className="control-input"
                  value={logSymbolFilter}
                  onChange={(e) => setLogSymbolFilter(e.target.value)}
                  placeholder="Filter symbol..."
                />
              </div>
            </div>

            {filteredLogs.length === 0 ? (
              <p className="muted" style={{ margin: 0 }}>
                No historical ingestion jobs match the selected filter yet.
              </p>
            ) : (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Time (UTC)</th>
                      <th>Provider</th>
                      <th>Instrument</th>
                      <th>TF</th>
                      <th>Provenance</th>
                      <th>Status</th>
                      <th>Fetched</th>
                      <th>Inserted</th>
                      <th>Duplicates</th>
                      <th>Missing</th>
                      <th>Invalid</th>
                      <th>Details / Error</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredLogs.map((row) => (
                      <tr key={row.id}>
                        <td className="mono" style={{ fontSize: 12 }}>
                          {formatUtcTimestamp(row.created_at)}
                        </td>
                        <td className="mono">{row.provider}</td>
                        <td>
                          <strong>
                            {row.symbol}@{row.exchange}
                          </strong>
                        </td>
                        <td className="mono">{row.timeframe}</td>
                        <td>
                          <span className="badge badge-muted">{row.provenance}</span>
                        </td>
                        <td>
                          <span className={`badge ${badgeClassForStatus(row.status)}`}>
                            {row.status}
                          </span>
                        </td>
                        <td className="num">{row.bars_fetched}</td>
                        <td className="num">{row.bars_inserted}</td>
                        <td className="num">{row.bars_skipped_duplicate}</td>
                        <td className="num">{row.missing_sessions_count}</td>
                        <td className="num">{row.invalid_bars_count}</td>
                        <td style={{ maxWidth: 280, fontSize: 12 }}>
                          {row.error_message || <span className="muted-faint">—</span>}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {subTab === 'providers' && (
        <div>
          <div className="kpi-grid">
            <div className="kpi-card">
              <div className="kpi-label">Registered Providers</div>
              <div className="kpi-value num">{providerHealthStats.total}</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Configured</div>
              <div className="kpi-value num">{providerHealthStats.configured}</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Healthy &amp; Reachable</div>
              <div className={`kpi-value num ${providerHealthStats.healthy > 0 ? 'positive' : 'negative'}`}>
                {providerHealthStats.healthy}
              </div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Failed / Rejected Runs</div>
              <div className={`kpi-value num ${providerHealthStats.failedRuns > 0 ? 'negative' : ''}`}>
                {providerHealthStats.failedRuns}
              </div>
            </div>
          </div>

          <div className="banner banner-warn">
            <strong>Credential Isolation:</strong> Server credentials (<code>KITE_*</code>, <code>UPSTOX_*</code>, <code>ANGEL_*</code>) live strictly in server environment variables and are never transmitted or rendered in the browser.
          </div>

          <div className="provider-grid">
            {providers.map((p) => (
              <section key={p.provider} className="provider-card" aria-label={`Provider ${p.capabilities.display_name}`}>
                <div className="provider-card-header">
                  <div>
                    <h3 className="card-title" style={{ marginBottom: 2 }}>
                      {p.capabilities.display_name}
                    </h3>
                    <div className="mono muted" style={{ fontSize: 12 }}>
                      {p.provider} · {p.capabilities.exchanges.join(', ')}
                    </div>
                  </div>
                  <span className={`badge ${badgeClassForStatus(p.status)}`}>
                    {p.status.toUpperCase()}
                  </span>
                </div>

                <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                  <span className={`badge ${p.configured ? 'badge-ok' : 'badge-bad'}`}>
                    {p.capabilities.requires_credentials
                      ? p.configured
                        ? 'Credentials Configured'
                        : 'Credentials Missing'
                      : 'Local / No Secret Required'}
                  </span>
                  {p.latency_ms !== null && (
                    <span className="badge badge-muted num">{p.latency_ms} ms</span>
                  )}
                  {p.provider === 'mock' && (
                    <span className="badge badge-demo">TESTING ONLY</span>
                  )}
                </div>

                <p className="muted" style={{ margin: '4px 0', fontSize: 13 }}>
                  {p.message}
                </p>

                <div className="provider-meta-row">
                  <span>Last Successful Ingestion</span>
                  <span className="mono">{formatUtcTimestamp(p.last_success_at)}</span>
                </div>
                <div className="provider-meta-row">
                  <span>Last Error</span>
                  <span className={p.last_error_at ? 'negative' : 'muted'}>
                    {p.last_error_at
                      ? `${formatUtcTimestamp(p.last_error_at)} — ${p.last_error_message ?? 'Error'}`
                      : 'None'}
                  </span>
                </div>
                <div className="provider-meta-row">
                  <span>Runs (Success / Fail)</span>
                  <span className="num">
                    {p.recent_success_count} / {p.recent_failure_count}
                  </span>
                </div>
                <div className="provider-meta-row">
                  <span>Timeframes</span>
                  <span className="mono">{p.capabilities.supported_timeframes.join(', ')}</span>
                </div>
                <div className="provider-meta-row">
                  <span>Corporate Actions</span>
                  <span>{p.capabilities.supports_corporate_actions ? 'Supported' : 'Not Supported'}</span>
                </div>
                <div className="provider-meta-row">
                  <span>Rate Limits</span>
                  <span style={{ textAlign: 'right' }}>{p.capabilities.rate_limit_summary}</span>
                </div>
                <div className="provider-meta-row">
                  <span>Coverage &amp; Licensing</span>
                  <span style={{ textAlign: 'right' }}>
                    {p.capabilities.historical_coverage_summary} ({p.capabilities.pricing_summary})
                  </span>
                </div>
              </section>
            ))}
          </div>
        </div>
      )}

      {subTab === 'coverage' && (
        <div>
          <div className="kpi-grid">
            <div className="kpi-card">
              <div className="kpi-label">Real Equity Instruments</div>
              <div className="kpi-value num">{coverageStats.realInstruments}</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Synthetic Sample Instruments</div>
              <div className="kpi-value num">{coverageStats.syntheticInstruments}</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Real Historical Candles</div>
              <div className="kpi-value num">{coverageStats.realCandles}</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Missing Trading Sessions</div>
              <div className={`kpi-value num ${coverageStats.missingSessions > 0 ? 'negative' : 'positive'}`}>
                {coverageStats.missingSessions}
              </div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Duplicates Skipped</div>
              <div className="kpi-value num">{coverageStats.duplicatesSkipped}</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Invalid OHLCV Records</div>
              <div className={`kpi-value num ${coverageStats.invalidOhlcv > 0 ? 'negative' : 'positive'}`}>
                {coverageStats.invalidOhlcv}
              </div>
            </div>
          </div>

          <div className="banner banner-warn">
            <strong>Strict Provenance Separation:</strong> Synthetic sample data (<code>LQDEMO@SAMPLE</code>) and mock test fixtures are never labeled or merged as real NSE/BSE exchange history.
          </div>

          <div className="card">
            <div
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                flexWrap: 'wrap',
                gap: 10,
                marginBottom: 12,
              }}
            >
              <h3 className="card-title" style={{ margin: 0 }}>
                Per-Instrument Data Coverage &amp; Quality Audit
              </h3>
              <select
                aria-label="Filter coverage by data type"
                className="control-select"
                value={coverageFilter}
                onChange={(e) => setCoverageFilter(e.target.value as 'all' | 'real' | 'synthetic')}
              >
                <option value="all">All Instruments (Real &amp; Synthetic Separated)</option>
                <option value="real">Real Market Data Only (NSE / BSE)</option>
                <option value="synthetic">Synthetic Sample Only</option>
              </select>
            </div>

            {filteredCoverage.length === 0 ? (
              <p className="muted" style={{ margin: 0 }}>
                No market-data series stored matching this filter yet.
              </p>
            ) : (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Instrument</th>
                      <th>Provenance Label</th>
                      <th>TF</th>
                      <th>Bars</th>
                      <th>Earliest Date</th>
                      <th>Latest Date</th>
                      <th>Missing Sessions</th>
                      <th>Duplicates</th>
                      <th>Invalid OHLCV</th>
                      <th>Corporate Actions</th>
                      <th>Sources / Providers</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredCoverage.map((item) => {
                      const prov = provenanceBadge(item.provenance, item.is_sample);
                      const rowKey = `${item.instrument_id}:${item.timeframe}`;
                      return (
                        <tr key={rowKey}>
                          <td>
                            <strong>
                              {item.symbol}@{item.exchange}
                            </strong>
                            {(item.isin || item.sector) && (
                              <div className="muted" style={{ fontSize: 11 }}>
                                {[item.isin, item.sector].filter(Boolean).join(' · ')}
                              </div>
                            )}
                          </td>
                          <td>
                            <span className={`badge ${prov.cls}`}>{prov.label}</span>
                          </td>
                          <td className="mono">{item.timeframe}</td>
                          <td className="num">{item.candle_count}</td>
                          <td className="mono">{formatIsoDate(item.earliest_bar_time)}</td>
                          <td className="mono">{formatIsoDate(item.latest_bar_time)}</td>
                          <td>
                            {item.missing_sessions_count === 0 ? (
                              <span className="positive num">0</span>
                            ) : (
                              <button
                                type="button"
                                className="btn btn-secondary"
                                style={{ padding: '3px 8px', fontSize: 12 }}
                                onClick={() =>
                                  setExpandedMissingKey(expandedMissingKey === rowKey ? null : rowKey)
                                }
                              >
                                {item.missing_sessions_count} gaps
                              </button>
                            )}
                          </td>
                          <td className="num">{item.duplicate_records_count}</td>
                          <td className={`num ${item.invalid_ohlcv_count > 0 ? 'negative' : 'positive'}`}>
                            {item.invalid_ohlcv_count}
                          </td>
                          <td>
                            {item.corporate_actions_count === 0 ? (
                              <span className="muted-faint">0</span>
                            ) : (
                              <button
                                type="button"
                                className="btn btn-secondary"
                                style={{ padding: '3px 8px', fontSize: 12 }}
                                onClick={() =>
                                  void (async () => {
                                    const items = await onLoadCorporateActions(item.instrument_id);
                                    setSelectedCorpInst({
                                      symbol: item.symbol,
                                      exchange: item.exchange,
                                      items,
                                    });
                                  })()
                                }
                              >
                                {item.corporate_actions_count} actions
                              </button>
                            )}
                          </td>
                          <td className="mono" style={{ fontSize: 12 }}>
                            {item.sources.length > 0 ? item.sources.join(', ') : 'none'}
                            {item.mapped_providers.length > 0 && (
                              <div className="muted" style={{ fontSize: 11 }}>
                                mapped: {item.mapped_providers.join(', ')}
                              </div>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}

            {expandedMissingKey && (
              <div className="banner banner-warn" style={{ marginTop: 14, marginBottom: 0 }}>
                <strong>Missing Trading Sessions ({expandedMissingKey.split(':')[1]}): </strong>
                <span className="mono">
                  {filteredCoverage
                    .find((c) => `${c.instrument_id}:${c.timeframe}` === expandedMissingKey)
                    ?.missing_sessions.join(', ') || 'None'}
                </span>
              </div>
            )}
          </div>

          {selectedCorpInst && (
            <div className="card">
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
                <h3 className="card-title" style={{ margin: 0 }}>
                  Corporate Actions — {selectedCorpInst.symbol}@{selectedCorpInst.exchange}
                </h3>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setSelectedCorpInst(null)}
                >
                  Close
                </button>
              </div>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Ex-Date</th>
                      <th>Action Type</th>
                      <th>Ratio</th>
                      <th>Cash Amount</th>
                      <th>Source</th>
                      <th>Notes</th>
                    </tr>
                  </thead>
                  <tbody>
                    {selectedCorpInst.items.map((act) => (
                      <tr key={act.id}>
                        <td className="mono">{act.ex_date}</td>
                        <td className="mono">{act.action_type}</td>
                        <td className="num">
                          {act.ratio_numerator && act.ratio_denominator
                            ? `${act.ratio_numerator}:${act.ratio_denominator}`
                            : '—'}
                        </td>
                        <td className="num">{act.cash_amount ? `₹ ${act.cash_amount}` : '—'}</td>
                        <td className="mono">{act.source}</td>
                        <td>{act.notes || '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
