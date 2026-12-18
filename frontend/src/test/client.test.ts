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
});
