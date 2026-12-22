import { describe, expect, it, vi } from 'vitest';
import { ApiError, LegendQuantClient } from '../api/client';

describe('LegendQuantClient', () => {
  it('sends bearer auth header on protected routes and parses JSON errors', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith('/api/v1/health')) {
        expect((init?.headers as Record<string, string>)?.Authorization).toBeUndefined();
        return new Response(JSON.stringify({ status: 'ok', live_trading_enabled: false }), {
          status: 200,
        });
      }
      const authHeader = (init?.headers as Record<string, string>)?.Authorization;
      if (authHeader !== 'Bearer secret-123') {
        return new Response(JSON.stringify({ detail: 'Invalid API token.' }), { status: 401 });
      }
      return new Response(JSON.stringify([]), { status: 200 });
    });

    vi.stubGlobal('fetch', fetchMock);
    const client = new LegendQuantClient('http://127.0.0.1:8000', 'secret-123');

    const health = await client.health();
    expect(health.live_trading_enabled).toBe(false);

    const accts = await client.listAccounts();
    expect(accts).toEqual([]);

    client.setConfig('http://127.0.0.1:8000', 'bad-token');
    await expect(client.listAccounts()).rejects.toThrowError(ApiError);
    vi.unstubAllGlobals();
  });

  it('always includes is_paper=1 on createAccount', async () => {
    let sentBody = '';
    vi.stubGlobal(
      'fetch',
      vi.fn(async (_url: RequestInfo | URL, init?: RequestInit) => {
        sentBody = String(init?.body ?? '');
        return new Response(
          JSON.stringify({
            account: {
              id: 'a1',
              name: 'paper_one',
              account_type: 'user_paper',
              currency: 'INR',
              initial_cash: '500000.00',
              cash: '500000.00',
              peak_equity: '500000.00',
              is_paper: 1,
              created_at: '2026-12-18T00:00:00Z',
              updated_at: '2026-12-18T00:00:00Z',
            },
            risk_limits: {
              id: 'r1',
              account_id: 'a1',
              risk_fraction: '0.01',
              stop_fraction: '0.02',
              max_daily_loss_fraction: '0.02',
              max_drawdown_fraction: '0.10',
              max_open_positions: 3,
              max_orders_per_run: 10,
              kill_switch: 0,
              updated_at: '2026-12-18T00:00:00Z',
            },
          }),
          { status: 201 },
        );
      }),
    );

    const client = new LegendQuantClient('', 'tok');
    await client.createAccount({ name: 'paper_one', initial_cash: '500000.00' });
    expect(JSON.parse(sentBody)).toMatchObject({ name: 'paper_one', is_paper: 1 });
    vi.unstubAllGlobals();
  });

  it('surfaces actionable diagnostics for empty 500, 502 proxy JSON, and network errors', async () => {
    const captureError = async (fn: () => Promise<unknown>): Promise<ApiError> => {
      try {
        await fn();
      } catch (err) {
        expect(err).toBeInstanceOf(ApiError);
        return err as ApiError;
      }
      throw new Error('Expected promise to reject with ApiError');
    };

    vi.stubGlobal(
      'fetch',
      vi.fn(async () => new Response('', { status: 500 })),
    );
    const client = new LegendQuantClient('', 'tok');
    const err500 = await captureError(() => client.health());
    expect(err500.status).toBe(500);
    expect(err500.message).toContain('127.0.0.1:8000');

    vi.stubGlobal(
      'fetch',
      vi.fn(
        async () =>
          new Response(
            JSON.stringify({
              detail:
                'Backend API unreachable at http://127.0.0.1:8000 (ECONNREFUSED). Start uvicorn before authenticating.',
            }),
            { status: 502 },
          ),
      ),
    );
    const err502 = await captureError(() => client.health());
    expect(err502.status).toBe(502);
    expect(err502.message).toContain('Backend API unreachable at http://127.0.0.1:8000');

    vi.stubGlobal(
      'fetch',
      vi.fn(async () => {
        throw new TypeError('Failed to fetch');
      }),
    );
    const errNet = await captureError(() => client.health());
    expect(errNet.status).toBe(0);
    expect(errNet.message).toContain('Verify FastAPI uvicorn is running');
    vi.unstubAllGlobals();
  });

  it('calls Phase 4E Data Manager endpoints with bearer auth and exact query params', async () => {
    const seen: Array<{ url: string; method: string; auth?: string; body?: string }> = [];
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const headers = (init?.headers as Record<string, string>) ?? {};
        seen.push({
          url,
          method: init?.method ?? 'GET',
          auth: headers.Authorization,
          body: init?.body ? String(init.body) : undefined,
        });
        return new Response(JSON.stringify([]), { status: 200 });
      }),
    );

    const client = new LegendQuantClient('http://127.0.0.1:8000', 'dm-token');
    await client.listProviders();
    await client.listDataCoverage();
    await client.listIngestionLogs({ provider: 'mock', symbol: 'TCS', limit: 25 });
    await client.ingestHistoricalData({
      provider: 'historical_csv',
      symbol: 'TCS',
      exchange: 'NSE',
      timeframe: '1d',
      prevent_duplicate_range: true,
    });
    await client.listCorporateActions('inst-tcs');

    expect(seen).toHaveLength(5);
    expect(seen.every((s) => s.auth === 'Bearer dm-token')).toBe(true);
    expect(seen[0].url).toBe('http://127.0.0.1:8000/api/v1/market-data/providers');
    expect(seen[1].url).toBe('http://127.0.0.1:8000/api/v1/market-data/coverage');
    expect(seen[2].url).toBe(
      'http://127.0.0.1:8000/api/v1/market-data/ingestion-logs?provider=mock&symbol=TCS&limit=25',
    );
    expect(seen[3].method).toBe('POST');
    expect(JSON.parse(seen[3].body ?? '{}')).toMatchObject({
      provider: 'historical_csv',
      symbol: 'TCS',
      prevent_duplicate_range: true,
    });
    expect(seen[4].url).toBe('http://127.0.0.1:8000/api/v1/instruments/inst-tcs/corporate-actions');
    vi.unstubAllGlobals();
  });

  it('calls Phase 4F Research Engine endpoints with bearer auth and exact payloads', async () => {
    const seen: Array<{ url: string; method: string; auth?: string; body?: string }> = [];
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const headers = (init?.headers as Record<string, string>) ?? {};
        seen.push({
          url,
          method: init?.method ?? 'GET',
          auth: headers.Authorization,
          body: init?.body ? String(init.body) : undefined,
        });
        return new Response(JSON.stringify([]), { status: 200 });
      }),
    );

    const client = new LegendQuantClient('http://127.0.0.1:8000', 'rf-token');
    await client.listResearchStrategies();
    await client.runMultiStockScan({ provenance_mode: 'real_only', trend_condition: 'stage2', sort_by: 'score' });
    await client.runResearchBacktest({ strategy_code: 'quant_momentum', include_sample: false });
    await client.runWalkForward({ strategy_code: 'minervini', n_splits: 3, embargo_bars: 1 });
    await client.compareStrategies({ strategy_codes: ['quant_momentum', 'weinstein'] });
    await client.listResearchRuns({ run_type: 'backtest', limit: 20 });
    await client.getResearchRunDetail('run-123');

    expect(seen).toHaveLength(7);
    expect(seen.every((s) => s.auth === 'Bearer rf-token')).toBe(true);
    expect(seen[0].url).toBe('http://127.0.0.1:8000/api/v1/research/strategies');
    expect(seen[1].url).toBe('http://127.0.0.1:8000/api/v1/research/scanner');
    expect(seen[1].method).toBe('POST');
    expect(JSON.parse(seen[1].body ?? '{}')).toMatchObject({ provenance_mode: 'real_only', trend_condition: 'stage2' });
    expect(seen[2].url).toBe('http://127.0.0.1:8000/api/v1/research/backtest');
    expect(seen[3].url).toBe('http://127.0.0.1:8000/api/v1/research/walk-forward');
    expect(JSON.parse(seen[3].body ?? '{}')).toMatchObject({ strategy_code: 'minervini', n_splits: 3, embargo_bars: 1 });
    expect(seen[4].url).toBe('http://127.0.0.1:8000/api/v1/research/compare');
    expect(seen[5].url).toBe('http://127.0.0.1:8000/api/v1/research/runs?run_type=backtest&limit=20');
    expect(seen[6].url).toBe('http://127.0.0.1:8000/api/v1/research/runs/run-123');
    vi.unstubAllGlobals();
  });

  it('calls Phase 4G-1A resolved candles and position corporate-action continuity endpoints', async () => {
    const seen: Array<{ url: string; method: string; auth?: string; body?: string }> = [];
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        seen.push({
          url: String(input),
          method: init?.method ?? 'GET',
          auth: (init?.headers as Record<string, string>)?.Authorization,
          body: init?.body ? String(init.body) : undefined,
        });
        return new Response(JSON.stringify({ account_id: 'a1', applied_count: 0, adjustments: [] }), {
          status: 200,
        });
      }),
    );

    const client = new LegendQuantClient('http://127.0.0.1:8000', 'tok-4g1a');
    await client.listCandles('inst-tcs', '1d', true, 'split_bonus');
    await client.reconcilePositionCorporateActions('a1', '2024-06-01');
    await client.getPositionCorporateActions('pos-1');

    expect(seen).toHaveLength(3);
    expect(seen[0].url).toBe(
      'http://127.0.0.1:8000/api/v1/market-data/candles?instrument_id=inst-tcs&timeframe=1d&resolved=true&adjustment_mode=split_bonus',
    );
    expect(seen[1].url).toBe('http://127.0.0.1:8000/api/v1/positions/reconcile-corporate-actions');
    expect(JSON.parse(seen[1].body ?? '{}')).toEqual({ account_id: 'a1', as_of_date: '2024-06-01' });
    expect(seen[2].url).toBe('http://127.0.0.1:8000/api/v1/positions/pos-1/corporate-actions');
    vi.unstubAllGlobals();
  });

  it('calls Phase 4G-1B daily risk session and history endpoints with bearer auth', async () => {
    const seen: Array<{ url: string; method: string; auth?: string }> = [];
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        seen.push({
          url: String(input),
          method: init?.method ?? 'GET',
          auth: (init?.headers as Record<string, string>)?.Authorization,
        });
        return new Response(JSON.stringify([]), { status: 200 });
      }),
    );

    const client = new LegendQuantClient('http://127.0.0.1:8000', 'tok-4g1b');
    await client.getDailyRiskSession('acct-1', true);
    await client.listDailyRiskSessions('acct-1', 15);

    expect(seen).toHaveLength(2);
    expect(seen.every((s) => s.auth === 'Bearer tok-4g1b')).toBe(true);
    expect(seen[0].url).toBe(
      'http://127.0.0.1:8000/api/v1/risk/session/acct-1?initialize_if_missing=true',
    );
    expect(seen[1].url).toBe(
      'http://127.0.0.1:8000/api/v1/risk/sessions/acct-1?limit=15',
    );
    vi.unstubAllGlobals();
  });

  it('supports optional calendar_version_seq on listDataCoverage and research payloads while leaving scanInstruments active-only', async () => {
    const seen: Array<{ url: string; method: string; body?: string }> = [];
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        seen.push({
          url: String(input),
          method: init?.method ?? 'GET',
          body: init?.body ? String(init.body) : undefined,
        });
        return new Response(JSON.stringify([]), { status: 200 });
      }),
    );

    const client = new LegendQuantClient('http://127.0.0.1:8000', 'tok-maj03');
    await client.listDataCoverage();
    await client.listDataCoverage(2);
    await client.scanInstruments('1d');
    await client.runResearchBacktest({
      strategy_code: 'quant_momentum',
      calendar_version_seq: 2,
    });

    expect(seen).toHaveLength(4);
    expect(seen[0].url).toBe('http://127.0.0.1:8000/api/v1/market-data/coverage');
    expect(seen[1].url).toBe('http://127.0.0.1:8000/api/v1/market-data/coverage?calendar_version_seq=2');
    expect(seen[2].url).toBe('http://127.0.0.1:8000/api/v1/market-data/scan');
    expect(JSON.parse(seen[2].body ?? '{}')).toEqual({ timeframe: '1d' });
    expect(JSON.parse(seen[3].body ?? '{}')).toMatchObject({
      strategy_code: 'quant_momentum',
      calendar_version_seq: 2,
    });
    vi.unstubAllGlobals();
  });
});
