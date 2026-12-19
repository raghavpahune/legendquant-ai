import { useCallback, useEffect, useMemo, useState } from 'react';
import { ApiError, LegendQuantClient } from './api/client';
import { Layout } from './components/Layout';
import { BacktestingPage } from './pages/BacktestingPage';
import { DashboardPage } from './pages/DashboardPage';
import { DataManagerPage } from './pages/DataManagerPage';
import { MarketScannerPage } from './pages/MarketScannerPage';
import { OrdersPage } from './pages/OrdersPage';
import { PaperTradingPage } from './pages/PaperTradingPage';
import { PortfolioPage } from './pages/PortfolioPage';
import { PositionsPage } from './pages/PositionsPage';
import { QuantResearchPage } from './pages/QuantResearchPage';
import { RiskManagementPage } from './pages/RiskManagementPage';
import { SettingsPage } from './pages/SettingsPage';
import { StrategyLibraryPage } from './pages/StrategyLibraryPage';
import { TradesPage } from './pages/TradesPage';
import {
  applyDocumentTheme,
  persistThemePreference,
  readStoredThemePreference,
  resolveTheme,
  type ResolvedTheme,
  type ThemePreference,
} from './theme';
import type {
  Account,
  AuditLogItem,
  BacktestRunResult,
  Candle,
  DailyRiskSession,
  HealthDetailsResponse,
  HealthResponse,
  HistoricalIngestPayload,
  HistoricalIngestResult,
  IngestionLogItem,
  Instrument,
  InstrumentCoverageItem,
  InstrumentScanItem,
  JournalEntry,
  LegendStatus,
  MultiStockScanPayload,
  MultiStockScanSummary,
  OrderItem,
  PageId,
  PaperRunSummary,
  PortfolioSummary,
  PositionItem,
  ProviderStatusItem,
  ResearchBacktestPayload,
  ResearchRunSummary,
  ResearchStrategyItem,
  RiskDecision,
  RiskLimit,
  SignalItem,
  StrategyComparisonPayload,
  StrategyDefinition,
  WalkForwardPayload,
} from './types';

interface AppProps {
  initialClient?: LegendQuantClient;
  initialToken?: string;
  initialPage?: PageId;
}

export function App({
  initialClient,
  initialToken = '',
  initialPage = 'dashboard',
}: AppProps) {
  const [activePage, setActivePage] = useState<PageId>(initialPage);
  const [themePreference, setThemePreference] = useState<ThemePreference>(() =>
    readStoredThemePreference(),
  );
  const [resolvedTheme, setResolvedTheme] = useState<ResolvedTheme>(() =>
    applyDocumentTheme(readStoredThemePreference()),
  );
  const [apiBaseUrl, setApiBaseUrl] = useState('');
  const [apiToken, setApiToken] = useState(initialToken);
  const [tokenPrompt, setTokenPrompt] = useState(initialToken);

  const client = useMemo(
    () => initialClient ?? new LegendQuantClient('', initialToken),
    [initialClient, initialToken],
  );

  const [busy, setBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthDetails, setHealthDetails] = useState<HealthDetailsResponse | null>(null);
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [selectedAccountId, setSelectedAccountId] = useState('');
  const [selectedInstrumentId, setSelectedInstrumentId] = useState('');
  const [portfolio, setPortfolio] = useState<PortfolioSummary | null>(null);
  const [riskLimits, setRiskLimits] = useState<RiskLimit | null>(null);
  const [riskDecisions, setRiskDecisions] = useState<RiskDecision[]>([]);
  const [dailyRiskSession, setDailyRiskSession] = useState<DailyRiskSession | null>(null);
  const [dailyRiskSessions, setDailyRiskSessions] = useState<DailyRiskSession[]>([]);
  const [positions, setPositions] = useState<PositionItem[]>([]);
  const [orders, setOrders] = useState<OrderItem[]>([]);
  const [journal, setJournal] = useState<JournalEntry[]>([]);
  const [audits, setAudits] = useState<AuditLogItem[]>([]);
  const [instruments, setInstruments] = useState<Instrument[]>([]);
  const [candles, setCandles] = useState<Candle[]>([]);
  const [providers, setProviders] = useState<ProviderStatusItem[]>([]);
  const [coverage, setCoverage] = useState<InstrumentCoverageItem[]>([]);
  const [ingestionLogs, setIngestionLogs] = useState<IngestionLogItem[]>([]);
  const [lastIngest, setLastIngest] = useState<HistoricalIngestResult | null>(null);
  const [scanResults, setScanResults] = useState<InstrumentScanItem[]>([]);
  const [quantScan, setQuantScan] = useState<MultiStockScanSummary | null>(null);
  const [strategies, setStrategies] = useState<StrategyDefinition[]>([]);
  const [researchStrategies, setResearchStrategies] = useState<ResearchStrategyItem[]>([]);
  const [researchRuns, setResearchRuns] = useState<ResearchRunSummary[]>([]);
  const [legends, setLegends] = useState<LegendStatus[]>([]);
  const [signals, setSignals] = useState<SignalItem[]>([]);
  const [backtestResult, setBacktestResult] = useState<BacktestRunResult | null>(null);
  const [lastRun, setLastRun] = useState<PaperRunSummary | null>(null);

  const isAuthenticated = healthDetails !== null;

  useEffect(() => {
    setResolvedTheme(applyDocumentTheme(themePreference));
    persistThemePreference(themePreference);

    if (
      themePreference !== 'system' ||
      typeof window === 'undefined' ||
      typeof window.matchMedia !== 'function'
    ) {
      return undefined;
    }
    const media = window.matchMedia('(prefers-color-scheme: dark)');
    const onChange = () => {
      setResolvedTheme(applyDocumentTheme('system'));
    };
    media.addEventListener?.('change', onChange);
    return () => {
      media.removeEventListener?.('change', onChange);
    };
  }, [themePreference]);

  const handleToggleTheme = () => {
    const nextTheme: ThemePreference = resolveTheme(themePreference) === 'dark' ? 'light' : 'dark';
    setThemePreference(nextTheme);
  };

  const refreshDataManager = useCallback(async () => {
    const [provList, covList, logList] = await Promise.all([
      client.listProviders(),
      client.listDataCoverage(),
      client.listIngestionLogs({ limit: 100 }),
    ]);
    setProviders(provList);
    setCoverage(covList);
    setIngestionLogs(logList);
  }, [client]);

  const refreshResearch = useCallback(async () => {
    const [resStrats, resRuns] = await Promise.all([
      client.listResearchStrategies(),
      client.listResearchRuns({ limit: 50 }),
    ]);
    setResearchStrategies(resStrats);
    setResearchRuns(resRuns);
  }, [client]);

  const refreshAccountScoped = useCallback(
    async (accountId: string) => {
      if (!accountId) {
        setPortfolio(null);
        setRiskLimits(null);
        setRiskDecisions([]);
        setDailyRiskSession(null);
        setDailyRiskSessions([]);
        setPositions([]);
        setOrders([]);
        setJournal([]);
        return;
      }
      const [port, lim, decs, pos, ord, jrn, aud, drSession, drHistory] = await Promise.all([
        client.getPortfolio(accountId),
        client.getRiskLimits(accountId),
        client.listRiskDecisions(accountId),
        client.listPositions(accountId),
        client.listOrders(accountId),
        client.listJournal(accountId),
        client.listAuditLogs(accountId),
        typeof client.getDailyRiskSession === 'function'
          ? client.getDailyRiskSession(accountId)
          : Promise.resolve(null),
        typeof client.listDailyRiskSessions === 'function'
          ? client.listDailyRiskSessions(accountId)
          : Promise.resolve([]),
      ]);
      setPortfolio(port);
      setRiskLimits(lim);
      setRiskDecisions(decs);
      setPositions(pos);
      setOrders(ord);
      setJournal(jrn);
      setAudits(aud);
      setDailyRiskSession(drSession);
      setDailyRiskSessions(drHistory);
    },
    [client],
  );

  const refreshAll = useCallback(
    async (preferredAccountId?: string, forceAuthFetch: boolean = false) => {
      const h = await client.health();
      setHealth(h);
      if (!forceAuthFetch && !initialClient) return;

      const [
        details,
        acctList,
        instList,
        stratList,
        legendList,
        sigList,
        provList,
        covList,
        logList,
        resStratList,
        resRunList,
      ] = await Promise.all([
        client.healthDetails(),
        client.listAccounts(),
        client.listInstruments(),
        client.listStrategies(),
        client.listLegends(),
        client.listSignals(),
        client.listProviders(),
        client.listDataCoverage(),
        client.listIngestionLogs({ limit: 100 }),
        client.listResearchStrategies(),
        client.listResearchRuns({ limit: 50 }),
      ]);
      setHealthDetails(details);
      setAccounts(acctList);
      setInstruments(instList);
      setStrategies(stratList);
      setLegends(legendList);
      setSignals(sigList);
      setProviders(provList);
      setCoverage(covList);
      setIngestionLogs(logList);
      setResearchStrategies(resStratList);
      setResearchRuns(resRunList);

      const chosenAcctId =
        (preferredAccountId && acctList.some((a) => a.id === preferredAccountId)
          ? preferredAccountId
          : acctList[0]?.id) ?? '';
      setSelectedAccountId(chosenAcctId);
      await refreshAccountScoped(chosenAcctId);

      const chosenInstId = instList[0]?.id ?? '';
      setSelectedInstrumentId(chosenInstId);
      if (chosenInstId) {
        setCandles(await client.listCandles(chosenInstId));
      } else {
        setCandles([]);
      }
    },
    [client, initialClient, refreshAccountScoped],
  );

  useEffect(() => {
    void (async () => {
      try {
        await refreshAll();
      } catch (err) {
        if (
          err instanceof ApiError &&
          (err.status === 401 || err.status === 503 || err.status >= 500)
        ) {
          setErrorMsg(err.message);
        }
      }
    })();
  }, [refreshAll]);

  const runAction = async <T,>(fn: () => Promise<T>, successMessage?: string): Promise<T> => {
    setBusy(true);
    setErrorMsg(null);
    if (successMessage) setStatusMsg(null);
    try {
      const res = await fn();
      if (successMessage) setStatusMsg(successMessage);
      return res;
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Request failed';
      setErrorMsg(msg);
      throw err;
    } finally {
      setBusy(false);
    }
  };

  const handleConnectToken = async (baseUrl: string, token: string) => {
    const cleanToken = token.trim();
    const cleanBaseUrl = baseUrl.trim();
    client.setConfig(cleanBaseUrl, cleanToken);
    setApiBaseUrl(cleanBaseUrl);
    setErrorMsg(null);
    setStatusMsg(null);
    setBusy(true);
    try {
      await refreshAll(undefined, true);
      setApiToken(cleanToken);
      setTokenPrompt(cleanToken);
      setStatusMsg('Authenticated with FastAPI backend.');
    } catch (err) {
      setHealthDetails(null);
      setApiToken('');
      setErrorMsg(err instanceof Error ? err.message : 'Authentication failed');
    } finally {
      setBusy(false);
    }
  };

  const handleSelectAccount = (accountId: string) => {
    setSelectedAccountId(accountId);
    void runAction(() => refreshAccountScoped(accountId));
  };

  const handleSeedDemoAndSample = async () => {
    await runAction(async () => {
      const seeded = await client.seedDemoAccount();
      await client.seedSampleStrategy();
      await client.ingestSampleData();
      await refreshAll(seeded.account.id, true);
    }, 'Demo account, sample strategy, and LQDEMO sample candles seeded.');
  };

  const handleRunSampleWorkflow = async () => {
    await runAction(async () => {
      const acct = accounts.find((a) => a.id === selectedAccountId);
      const summary = await client.runSamplePaperWorkflow(
        acct && acct.account_type !== 'synthetic_demo' ? { account_name: acct.name } : {},
      );
      setLastRun(summary);
      await refreshAll(summary.account_id, true);
    }, 'Sample paper-trading workflow persisted to database.');
  };

  const handleIngestHistorical = async (
    payload: HistoricalIngestPayload,
  ): Promise<HistoricalIngestResult> => {
    setBusy(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const res = await client.ingestHistoricalData(payload);
      setLastIngest(res);
      setInstruments(await client.listInstruments());
      await refreshDataManager();
      setStatusMsg(
        `Historical ingestion ${res.status} (${res.provider}): ${res.candles_inserted} inserted, ${res.candles_skipped_duplicate} skipped duplicate.`,
      );
      return res;
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Historical ingestion failed';
      setErrorMsg(msg);
      // Always reload logs & provider health so rejected/failed attempts are immediately visible
      try {
        await refreshDataManager();
      } catch {
        // Ignore secondary refresh error if primary endpoint was unreachable
      }
      throw err;
    } finally {
      setBusy(false);
    }
  };

  return (
    <Layout
      activePage={activePage}
      onSelectPage={setActivePage}
      accounts={accounts}
      selectedAccountId={selectedAccountId}
      onSelectAccount={handleSelectAccount}
      isAuthenticated={isAuthenticated}
      liveTradingEnabled={health?.live_trading_enabled ?? false}
      resolvedTheme={resolvedTheme}
      onToggleTheme={handleToggleTheme}
    >
      {!isAuthenticated && activePage !== 'settings' && (
        <div className="card">
          <h3 className="card-title">API Authentication Required (Fail-Closed)</h3>
          <p className="muted" style={{ marginTop: 0, fontSize: 14 }}>
            Enter your server <code>API_TOKEN</code> to connect to the FastAPI backend. The token is stored in React memory only.
          </p>
          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
            <input
              aria-label="API Token"
              type="password"
              className="control-input"
              value={tokenPrompt}
              onChange={(e) => setTokenPrompt(e.target.value)}
              placeholder="Paste API_TOKEN"
              style={{ minWidth: 260 }}
            />
            <button
              type="button"
              className="btn btn-primary"
              disabled={busy || !tokenPrompt.trim()}
              onClick={() => void handleConnectToken(apiBaseUrl, tokenPrompt)}
            >
              Authenticate Session
            </button>
          </div>
        </div>
      )}

      {errorMsg && <div className="banner banner-error" role="alert">{errorMsg}</div>}
      {statusMsg && <div className="banner banner-ok" role="status">{statusMsg}</div>}

      {activePage === 'dashboard' && (
        <DashboardPage
          portfolio={portfolio}
          positions={positions}
          orders={orders}
          journal={journal}
          audits={audits}
          lastRun={lastRun}
          busy={busy}
          onSeedDemoAndSample={handleSeedDemoAndSample}
          onRunSampleWorkflow={handleRunSampleWorkflow}
        />
      )}

      {activePage === 'portfolio' && (
        <PortfolioPage
          accounts={accounts}
          selectedAccountId={selectedAccountId}
          portfolio={portfolio}
          busy={busy}
          onSelectAccount={handleSelectAccount}
          onCreateAccount={async (name, cash) => {
            await runAction(async () => {
              const res = await client.createAccount({ name, initial_cash: cash });
              await refreshAll(res.account.id, true);
            }, `Created paper account '${name}'.`);
          }}
          onSeedDemo={async () => {
            await runAction(async () => {
              const res = await client.seedDemoAccount();
              await refreshAll(res.account.id, true);
            }, 'Seeded synthetic demo account.');
          }}
          onResetDemo={async (acctId, confirmReset) => {
            await runAction(async () => {
              await client.resetDemoAccount(acctId, confirmReset);
              await refreshAll(acctId, true);
            }, 'Synthetic demo account reset (audit logs preserved).');
          }}
        />
      )}

      {activePage === 'positions' && (
        <PositionsPage
          positions={positions}
          instruments={instruments}
          busy={busy}
          onClosePosition={async (posId) => {
            await runAction(async () => {
              await client.closePosition(posId);
              await refreshAccountScoped(selectedAccountId);
            }, 'Closed open position and recorded trade journal entry.');
          }}
          onReconcileCorporateActions={async () => {
            await runAction(async () => {
              await client.reconcilePositionCorporateActions(selectedAccountId);
              await refreshAccountScoped(selectedAccountId);
            }, 'Reconciled open positions for corporate actions across ex-dates.');
          }}
        />
      )}

      {activePage === 'orders' && (
        <OrdersPage
          orders={orders}
          instruments={instruments}
          busy={busy}
          onExecuteOrder={async (orderId) => {
            await runAction(async () => {
              await client.executeOrder(orderId);
              await refreshAccountScoped(selectedAccountId);
            }, 'Executed paper order fill.');
          }}
        />
      )}

      {activePage === 'trades' && <TradesPage journal={journal} />}

      {activePage === 'strategies' && (
        <StrategyLibraryPage
          strategies={strategies}
          researchStrategies={researchStrategies}
          legends={legends}
          busy={busy}
          onSeedSampleStrategy={async () => {
            await runAction(async () => {
              await client.seedImplementedStrategies();
              setStrategies(await client.listStrategies());
              await refreshResearch();
            }, 'Seeded implemented strategy definitions.');
          }}
        />
      )}

      {activePage === 'scanner' && (
        <MarketScannerPage
          instruments={instruments}
          scanResults={scanResults}
          quantScan={quantScan}
          candles={candles}
          selectedInstrumentId={selectedInstrumentId}
          busy={busy}
          onIngestSample={async () => {
            await runAction(async () => {
              const res = await client.ingestSampleData();
              await refreshAll(undefined, true);
              setSelectedInstrumentId(res.instrument.id);
              setCandles(await client.listCandles(res.instrument.id));
            }, 'Ingested LQDEMO@SAMPLE sample candles.');
          }}
          onScan={async () => {
            await runAction(async () => {
              setScanResults(await client.scanInstruments());
            }, 'Completed market scan.');
          }}
          onRunQuantScan={async (payload: MultiStockScanPayload) => {
            await runAction(async () => {
              const res = await client.runMultiStockScan(payload);
              setQuantScan(res);
              if (res.results.length > 0) {
                const topId = res.results[0].instrument_id;
                setSelectedInstrumentId(topId);
                setCandles(await client.listCandles(topId));
              }
              await refreshResearch();
            }, 'Completed multi-stock quantitative scan.');
          }}
          onSelectInstrument={async (instId) => {
            await runAction(async () => {
              setSelectedInstrumentId(instId);
              setCandles(await client.listCandles(instId));
            });
          }}
        />
      )}

      {activePage === 'research' && (
        <QuantResearchPage
          instruments={instruments}
          researchStrategies={researchStrategies}
          researchRuns={researchRuns}
          busy={busy}
          onRunResearchBacktest={async (payload: ResearchBacktestPayload) =>
            runAction(async () => {
              const res = await client.runResearchBacktest(payload);
              await refreshResearch();
              return res;
            }, 'Completed quantitative research backtest.')
          }
          onRunWalkForward={async (payload: WalkForwardPayload) =>
            runAction(async () => {
              const wf = await client.runWalkForward(payload);
              await refreshResearch();
              return wf;
            }, 'Completed walk-forward out-of-sample validation.')
          }
          onRunCompare={async (payload: StrategyComparisonPayload) =>
            runAction(async () => {
              const cmp = await client.compareStrategies(payload);
              await refreshResearch();
              return cmp;
            }, 'Completed side-by-side strategy comparison.')
          }
          onRefreshHistory={async () => {
            await runAction(refreshResearch, 'Refreshed persisted research runs.');
          }}
          onLoadRunDetail={(runId) => client.getResearchRunDetail(runId)}
        />
      )}

      {activePage === 'data-manager' && (
        <DataManagerPage
          providers={providers}
          coverage={coverage}
          logs={ingestionLogs}
          instruments={instruments}
          lastIngest={lastIngest}
          busy={busy}
          onRefresh={async () => {
            await runAction(async () => {
              setInstruments(await client.listInstruments());
              await refreshDataManager();
            }, 'Refreshed provider health, coverage, and ingestion logs.');
          }}
          onIngestHistorical={handleIngestHistorical}
          onLoadCorporateActions={(instId) => client.listCorporateActions(instId)}
        />
      )}

      {activePage === 'risk' && (
        <RiskManagementPage
          accountId={selectedAccountId}
          riskLimits={riskLimits}
          dailySession={dailyRiskSession}
          sessionHistory={dailyRiskSessions}
          decisions={riskDecisions}
          busy={busy}
          onRefreshDailyRisk={async () => {
            await runAction(
              () => refreshAccountScoped(selectedAccountId),
              'Refreshed daily risk session baseline.',
            );
          }}
          onSaveLimits={async (payload) => {
            await runAction(async () => {
              const updated = await client.updateRiskLimits(selectedAccountId, payload);
              setRiskLimits(updated);
              await refreshAccountScoped(selectedAccountId);
            }, 'Updated risk limits.');
          }}
        />
      )}

      {activePage === 'paper' && (
        <PaperTradingPage
          accounts={accounts}
          selectedAccountId={selectedAccountId}
          onSelectAccount={handleSelectAccount}
          strategies={strategies}
          instruments={instruments}
          scanResults={scanResults}
          signals={signals}
          orders={orders}
          positions={positions}
          portfolio={portfolio}
          journal={journal}
          busy={busy}
          onSeedSetup={handleSeedDemoAndSample}
          onScan={async () => {
            await runAction(async () => {
              setScanResults(await client.scanInstruments());
            }, 'Scanned instruments.');
          }}
          onGenerateSignals={async (instId, code) =>
            runAction(async () => {
              const gen = await client.generateSignals(instId, code);
              setSignals(await client.listSignals());
              return gen;
            }, 'Signals evaluated and persisted.')
          }
          onEvaluateRisk={async (acctId, instId, sigId) =>
            runAction(async () => {
              const ev = await client.evaluateRisk({
                account_id: acctId,
                instrument_id: instId,
                ...(sigId ? { signal_id: sigId } : {}),
              });
              await refreshAccountScoped(acctId);
              return ev;
            })
          }
          onSubmitOrder={async (params) =>
            runAction(async () => {
              const ord = await client.submitOrder({
                ...params,
                side: 'buy',
                order_type: 'market_cap',
                idempotency_key: `ui-${params.signal_id}-${Date.now()}`,
              });
              await refreshAccountScoped(params.account_id);
              return ord;
            }, 'Submitted paper buy order.')
          }
          onExecuteOrder={async (orderId) => {
            await runAction(async () => {
              await client.executeOrder(orderId);
              await refreshAccountScoped(selectedAccountId);
            }, 'Executed fill and updated position & portfolio.');
          }}
          onClosePosition={async (posId) => {
            await runAction(async () => {
              await client.closePosition(posId);
              await refreshAccountScoped(selectedAccountId);
            }, 'Closed position and wrote trade journal entry.');
          }}
        />
      )}

      {activePage === 'backtesting' && (
        <BacktestingPage
          instruments={instruments}
          result={backtestResult}
          busy={busy}
          onRunBacktest={async (params) => {
            await runAction(async () => {
              setBacktestResult(await client.runBacktest(params));
            }, 'Completed backtest simulation.');
          }}
        />
      )}

      {activePage === 'settings' && (
        <SettingsPage
          apiBaseUrl={apiBaseUrl}
          apiToken={apiToken}
          health={health}
          healthDetails={healthDetails}
          themePreference={themePreference}
          resolvedTheme={resolvedTheme}
          onChangeThemePreference={setThemePreference}
          onSaveConnection={handleConnectToken}
        />
      )}
    </Layout>
  );
}
