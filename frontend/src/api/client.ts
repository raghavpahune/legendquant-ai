import type {
  Account,
  AccountWithLimits,
  AdjustmentMode,
  AuditLogItem,
  BacktestRunResult,
  Candle,
  CorporateActionItem,
  DailyRiskSession,
  HealthDetailsResponse,
  HealthResponse,
  HistoricalIngestPayload,
  HistoricalIngestResult,
  IngestionLogItem,
  Instrument,
  InstrumentCoverageItem,
  InstrumentMappingItem,
  InstrumentScanItem,
  JournalEntry,
  LegendStatus,
  MultiStockScanPayload,
  MultiStockScanSummary,
  OrderItem,
  OrderWithExecutions,
  PaperRunSummary,
  PortfolioSummary,
  PositionCorporateActionItem,
  PositionItem,
  PositionReconcileResponse,
  ProviderStatusItem,
  ResearchBacktestPayload,
  ResearchBacktestResult,
  ResearchRunDetail,
  ResearchRunSummary,
  ResearchStrategyItem,
  RiskDecision,
  RiskEvaluation,
  RiskLimit,
  SampleIngestResponse,
  SignalItem,
  StrategyComparisonPayload,
  StrategyComparisonResult,
  StrategyDefinition,
  WalkForwardPayload,
  WalkForwardResult,
} from '../types';

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export class LegendQuantClient {
  private baseUrl: string;
  private token: string;

  constructor(baseUrl: string = '', token: string = '') {
    this.baseUrl = baseUrl.replace(/\/+$/, '');
    this.token = token.trim();
  }

  setConfig(baseUrl: string, token: string): void {
    this.baseUrl = baseUrl.replace(/\/+$/, '');
    this.token = token.trim();
  }

  private async request<T>(
    path: string,
    init: RequestInit = {},
    authenticated: boolean = true,
  ): Promise<T> {
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
      ...(init.headers as Record<string, string> | undefined),
    };
    if (authenticated && this.token) {
      headers.Authorization = `Bearer ${this.token}`;
    }

    let res: Response;
    try {
      res = await fetch(`${this.baseUrl}${path}`, {
        ...init,
        headers,
      });
    } catch (err) {
      const reason = err instanceof Error ? err.message : 'Network failure';
      throw new ApiError(
        0,
        `Cannot reach backend API server (${reason}). Verify FastAPI uvicorn is running.`,
      );
    }

    const text = await res.text();
    let payload: unknown = null;
    if (text) {
      try {
        payload = JSON.parse(text);
      } catch {
        payload = text;
      }
    }

    if (!res.ok) {
      let detail = `HTTP ${res.status}`;
      if (payload && typeof payload === 'object' && 'detail' in payload) {
        const rawDetail = (payload as { detail: unknown }).detail;
        detail = typeof rawDetail === 'string' ? rawDetail : JSON.stringify(rawDetail);
      } else if (typeof payload === 'string' && payload.trim()) {
        const trimmed = payload.trim();
        detail = trimmed.startsWith('<')
          ? `HTTP ${res.status} (non-JSON error response from server/proxy)`
          : `HTTP ${res.status}: ${trimmed.slice(0, 160)}`;
      } else if (res.status >= 500) {
        detail = `HTTP ${res.status} (empty error response — verify FastAPI backend is running on 127.0.0.1:8000)`;
      }
      throw new ApiError(res.status, detail);
    }

    return payload as T;
  }

  health(): Promise<HealthResponse> {
    return this.request<HealthResponse>('/api/v1/health', { method: 'GET' }, false);
  }

  healthDetails(): Promise<HealthDetailsResponse> {
    return this.request<HealthDetailsResponse>('/api/v1/health/details', { method: 'GET' });
  }

  listAccounts(): Promise<Account[]> {
    return this.request<Account[]>('/api/v1/accounts');
  }

  createAccount(body: {
    name: string;
    initial_cash: string;
    currency?: string;
  }): Promise<AccountWithLimits> {
    return this.request<AccountWithLimits>('/api/v1/accounts', {
      method: 'POST',
      body: JSON.stringify({ ...body, is_paper: 1 }),
    });
  }

  seedDemoAccount(initialCash = '1000000.00'): Promise<AccountWithLimits> {
    return this.request<AccountWithLimits>('/api/v1/accounts/demo/seed', {
      method: 'POST',
      body: JSON.stringify({ initial_cash: initialCash }),
    });
  }

  resetDemoAccount(
    accountId: string,
    confirmReset: boolean,
    initialCash?: string,
  ): Promise<AccountWithLimits> {
    return this.request<AccountWithLimits>(`/api/v1/accounts/${accountId}/reset`, {
      method: 'POST',
      body: JSON.stringify({
        confirm_reset: confirmReset,
        ...(initialCash ? { initial_cash: initialCash } : {}),
      }),
    });
  }

  listInstruments(): Promise<Instrument[]> {
    return this.request<Instrument[]>('/api/v1/instruments');
  }

  listProviders(): Promise<ProviderStatusItem[]> {
    return this.request<ProviderStatusItem[]>('/api/v1/market-data/providers');
  }

  listDataCoverage(calendarVersionSeq?: number): Promise<InstrumentCoverageItem[]> {
    const qs =
      calendarVersionSeq !== undefined && calendarVersionSeq !== null
        ? `?calendar_version_seq=${encodeURIComponent(String(calendarVersionSeq))}`
        : '';
    return this.request<InstrumentCoverageItem[]>(`/api/v1/market-data/coverage${qs}`);
  }

  ingestHistoricalData(body: HistoricalIngestPayload): Promise<HistoricalIngestResult> {
    return this.request<HistoricalIngestResult>('/api/v1/market-data/ingest-historical', {
      method: 'POST',
      body: JSON.stringify(body),
    });
  }

  listIngestionLogs(params?: {
    provider?: string;
    symbol?: string;
    limit?: number;
  }): Promise<IngestionLogItem[]> {
    const query = new URLSearchParams();
    if (params?.provider) query.set('provider', params.provider);
    if (params?.symbol) query.set('symbol', params.symbol);
    if (params?.limit) query.set('limit', String(params.limit));
    const qs = query.toString();
    return this.request<IngestionLogItem[]>(
      `/api/v1/market-data/ingestion-logs${qs ? `?${qs}` : ''}`,
    );
  }

  listInstrumentMappings(instrumentId: string): Promise<InstrumentMappingItem[]> {
    return this.request<InstrumentMappingItem[]>(`/api/v1/instruments/${instrumentId}/mappings`);
  }

  listCorporateActions(instrumentId: string): Promise<CorporateActionItem[]> {
    return this.request<CorporateActionItem[]>(
      `/api/v1/instruments/${instrumentId}/corporate-actions`,
    );
  }

  ingestSampleData(): Promise<SampleIngestResponse> {
    return this.request<SampleIngestResponse>('/api/v1/market-data/ingest-sample', {
      method: 'POST',
    });
  }

  listCandles(
    instrumentId: string,
    timeframe = '1d',
    resolved = false,
    adjustmentMode: AdjustmentMode = 'unadjusted',
  ): Promise<Candle[]> {
    const params = new URLSearchParams({ instrument_id: instrumentId, timeframe });
    if (resolved) {
      params.set('resolved', 'true');
      params.set('adjustment_mode', adjustmentMode);
    }
    return this.request<Candle[]>(`/api/v1/market-data/candles?${params.toString()}`);
  }

  scanInstruments(timeframe = '1d'): Promise<InstrumentScanItem[]> {
    return this.request<InstrumentScanItem[]>('/api/v1/market-data/scan', {
      method: 'POST',
      body: JSON.stringify({ timeframe }),
    });
  }

  listStrategies(): Promise<StrategyDefinition[]> {
    return this.request<StrategyDefinition[]>('/api/v1/strategies');
  }

  seedSampleStrategy(): Promise<StrategyDefinition> {
    return this.request<StrategyDefinition>('/api/v1/strategies/seed-sample', {
      method: 'POST',
    });
  }

  seedImplementedStrategies(): Promise<StrategyDefinition[]> {
    return this.request<StrategyDefinition[]>('/api/v1/strategies/seed-implemented', {
      method: 'POST',
    });
  }

  listLegends(): Promise<LegendStatus[]> {
    return this.request<LegendStatus[]>('/api/v1/strategies/legends');
  }

  listSignals(instrumentId?: string): Promise<SignalItem[]> {
    const query = instrumentId ? `?instrument_id=${encodeURIComponent(instrumentId)}` : '';
    return this.request<SignalItem[]>(`/api/v1/signals${query}`);
  }

  generateSignals(instrumentId: string, strategyCode = 'sample_sma_volume'): Promise<SignalItem[]> {
    return this.request<SignalItem[]>('/api/v1/signals/generate', {
      method: 'POST',
      body: JSON.stringify({
        instrument_id: instrumentId,
        strategy_code: strategyCode,
        timeframe: '1d',
      }),
    });
  }

  getRiskLimits(accountId: string): Promise<RiskLimit> {
    return this.request<RiskLimit>(`/api/v1/risk/limits/${accountId}`);
  }

  updateRiskLimits(
    accountId: string,
    body: {
      risk_fraction: string;
      stop_fraction: string;
      max_daily_loss_fraction: string;
      max_drawdown_fraction: string;
      max_open_positions: number;
      max_orders_per_run: number;
      kill_switch: boolean;
    },
  ): Promise<RiskLimit> {
    return this.request<RiskLimit>(`/api/v1/risk/limits/${accountId}`, {
      method: 'PUT',
      body: JSON.stringify(body),
    });
  }

  listRiskDecisions(accountId: string): Promise<RiskDecision[]> {
    return this.request<RiskDecision[]>(
      `/api/v1/risk/decisions?account_id=${encodeURIComponent(accountId)}`,
    );
  }

  evaluateRisk(body: {
    account_id: string;
    instrument_id: string;
    signal_id?: string;
    signal_close?: string;
  }): Promise<RiskEvaluation> {
    return this.request<RiskEvaluation>('/api/v1/risk/evaluate', {
      method: 'POST',
      body: JSON.stringify(body),
    });
  }

  getDailyRiskSession(
    accountId: string,
    initializeIfMissing: boolean = true,
  ): Promise<DailyRiskSession> {
    return this.request<DailyRiskSession>(
      `/api/v1/risk/session/${encodeURIComponent(accountId)}?initialize_if_missing=${initializeIfMissing}`,
    );
  }

  listDailyRiskSessions(accountId: string, limit: number = 30): Promise<DailyRiskSession[]> {
    return this.request<DailyRiskSession[]>(
      `/api/v1/risk/sessions/${encodeURIComponent(accountId)}?limit=${limit}`,
    );
  }

  listOrders(accountId: string): Promise<OrderItem[]> {
    return this.request<OrderItem[]>(
      `/api/v1/orders?account_id=${encodeURIComponent(accountId)}`,
    );
  }

  submitOrder(body: {
    account_id: string;
    instrument_id: string;
    side: 'buy' | 'sell';
    order_type?: 'market' | 'market_cap' | 'limit' | 'stop';
    requested_quantity: number;
    signal_id?: string;
    risk_decision_id?: string;
    strategy_code?: string;
    limit_price?: string;
    stop_price?: string;
    idempotency_key?: string;
  }): Promise<OrderItem> {
    return this.request<OrderItem>('/api/v1/orders', {
      method: 'POST',
      body: JSON.stringify(body),
    });
  }

  executeOrder(
    orderId: string,
    fillPrice?: string,
    exitReason = 'manual_exit',
  ): Promise<OrderWithExecutions> {
    return this.request<OrderWithExecutions>(`/api/v1/orders/${orderId}/execute`, {
      method: 'POST',
      body: JSON.stringify({
        ...(fillPrice ? { fill_price: fillPrice } : {}),
        exit_reason: exitReason,
      }),
    });
  }

  listPositions(accountId: string): Promise<PositionItem[]> {
    return this.request<PositionItem[]>(
      `/api/v1/positions?account_id=${encodeURIComponent(accountId)}`,
    );
  }

  closePosition(
    positionId: string,
    fillPrice?: string,
    exitReason = 'manual_exit',
  ): Promise<OrderItem> {
    return this.request<OrderItem>(`/api/v1/positions/${positionId}/close`, {
      method: 'POST',
      body: JSON.stringify({
        ...(fillPrice ? { fill_price: fillPrice } : {}),
        exit_reason: exitReason,
      }),
    });
  }

  getPositionCorporateActions(positionId: string): Promise<PositionCorporateActionItem[]> {
    return this.request<PositionCorporateActionItem[]>(
      `/api/v1/positions/${positionId}/corporate-actions`,
    );
  }

  reconcilePositionCorporateActions(
    accountId: string,
    asOfDate?: string,
  ): Promise<PositionReconcileResponse> {
    return this.request<PositionReconcileResponse>('/api/v1/positions/reconcile-corporate-actions', {
      method: 'POST',
      body: JSON.stringify({
        account_id: accountId,
        ...(asOfDate ? { as_of_date: asOfDate } : {}),
      }),
    });
  }

  getPortfolio(accountId: string): Promise<PortfolioSummary> {
    return this.request<PortfolioSummary>(`/api/v1/portfolio/${accountId}`);
  }

  listJournal(accountId: string): Promise<JournalEntry[]> {
    return this.request<JournalEntry[]>(
      `/api/v1/journal?account_id=${encodeURIComponent(accountId)}`,
    );
  }

  listAuditLogs(accountId?: string): Promise<AuditLogItem[]> {
    const query = accountId ? `?account_id=${encodeURIComponent(accountId)}` : '';
    return this.request<AuditLogItem[]>(`/api/v1/audit-logs${query}`);
  }

  runBacktest(body: {
    instrument_id?: string;
    initial_cash?: string;
    risk_fraction?: string;
    stop_fraction?: string;
    volume_participation?: string;
    target_fraction?: string;
    adjustment_mode?: AdjustmentMode;
  }): Promise<BacktestRunResult> {
    return this.request<BacktestRunResult>('/api/v1/backtests/run', {
      method: 'POST',
      body: JSON.stringify(body),
    });
  }

  runSamplePaperWorkflow(body?: {
    account_name?: string;
    initial_cash?: string;
  }): Promise<PaperRunSummary> {
    return this.request<PaperRunSummary>('/api/v1/paper-trading/run-sample', {
      method: 'POST',
      body: JSON.stringify(body ?? {}),
    });
  }

  listResearchStrategies(): Promise<ResearchStrategyItem[]> {
    return this.request<ResearchStrategyItem[]>('/api/v1/research/strategies');
  }

  runMultiStockScan(body: MultiStockScanPayload): Promise<MultiStockScanSummary> {
    return this.request<MultiStockScanSummary>('/api/v1/research/scanner', {
      method: 'POST',
      body: JSON.stringify(body),
    });
  }

  runResearchBacktest(body: ResearchBacktestPayload): Promise<ResearchBacktestResult> {
    return this.request<ResearchBacktestResult>('/api/v1/research/backtest', {
      method: 'POST',
      body: JSON.stringify(body),
    });
  }

  runWalkForward(body: WalkForwardPayload): Promise<WalkForwardResult> {
    return this.request<WalkForwardResult>('/api/v1/research/walk-forward', {
      method: 'POST',
      body: JSON.stringify(body),
    });
  }

  compareStrategies(body: StrategyComparisonPayload): Promise<StrategyComparisonResult> {
    return this.request<StrategyComparisonResult>('/api/v1/research/compare', {
      method: 'POST',
      body: JSON.stringify(body),
    });
  }

  listResearchRuns(params?: {
    run_type?: string;
    strategy_code?: string;
    limit?: number;
  }): Promise<ResearchRunSummary[]> {
    const q = new URLSearchParams();
    if (params?.run_type) q.set('run_type', params.run_type);
    if (params?.strategy_code) q.set('strategy_code', params.strategy_code);
    if (params?.limit) q.set('limit', String(params.limit));
    const qs = q.toString();
    return this.request<ResearchRunSummary[]>(`/api/v1/research/runs${qs ? `?${qs}` : ''}`);
  }

  getResearchRunDetail(runId: string): Promise<ResearchRunDetail> {
    return this.request<ResearchRunDetail>(`/api/v1/research/runs/${runId}`);
  }
}
