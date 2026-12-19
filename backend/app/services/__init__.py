"""Persistence and paper-trading workflow services."""

from app.services.accounts import (
    DEMO_ACCOUNT_NAME,
    create_paper_account,
    get_account,
    get_account_by_name,
    get_account_with_limits,
    get_or_create_demo_account,
    reset_demo_account,
)
from app.services.audit import list_audit_logs, record_audit
from app.services.exceptions import (
    DemoAccountProtectionError,
    DuplicateOrderError,
    DuplicateSignalError,
    InsufficientCashError,
    LiveAccountForbiddenError,
    PersistenceError,
    ProvenanceMismatchError,
)
from app.services.executions import record_execution
from app.services.instruments import (
    get_or_create_instrument,
    list_instrument_mappings,
    register_instrument_mapping,
)
from app.services.journal import list_journal_entries, record_journal_entry
from app.services.market_data import (
    InstrumentCoverageSummary,
    ProviderIngestionSummary,
    ProviderLogSummary,
    get_data_coverage,
    ingest_bars,
    ingest_from_provider,
    list_corporate_actions,
    list_ingestion_logs,
    load_candles_as_bars,
    record_corporate_actions,
    summarize_provider_logs,
)
from app.services.orders import create_order, update_order_status
from app.services.research import (
    execute_and_persist_backtest,
    execute_and_persist_comparison,
    execute_and_persist_scan,
    execute_and_persist_walk_forward,
    get_research_run,
    list_research_runs,
    list_strategy_historical_performance,
)
from app.services.paper_execution import (
    InstrumentScanItem,
    close_open_position,
    evaluate_entry_risk_for_account,
    evaluate_strategy_for_instrument,
    execute_paper_order,
    generate_signals_for_instrument,
    scan_instruments,
    submit_paper_order,
)
from app.services.paper_workflow import PaperRunSummary, run_paper_trading_workflow
from app.services.portfolio import (
    PortfolioSummary,
    credit_from_sell,
    debit_for_buy,
    get_portfolio_summary,
    update_peak_equity,
)
from app.services.positions import close_or_reduce_position, get_open_position, open_position
from app.services.risk_decisions import (
    record_risk_decision,
    to_domain_limits,
    update_risk_limits,
)
from app.services.signals import record_signal
from app.services.strategies import (
    ensure_sample_strategy,
    ensure_strategy_for_code,
    get_or_create_strategy,
    seed_available_strategies,
)

__all__ = [
    "DEMO_ACCOUNT_NAME",
    "DemoAccountProtectionError",
    "DuplicateOrderError",
    "DuplicateSignalError",
    "InstrumentCoverageSummary",
    "InstrumentScanItem",
    "InsufficientCashError",
    "LiveAccountForbiddenError",
    "PaperRunSummary",
    "PersistenceError",
    "PortfolioSummary",
    "ProviderIngestionSummary",
    "ProviderLogSummary",
    "ProvenanceMismatchError",
    "close_open_position",
    "close_or_reduce_position",
    "create_order",
    "create_paper_account",
    "credit_from_sell",
    "debit_for_buy",
    "ensure_sample_strategy",
    "ensure_strategy_for_code",
    "evaluate_entry_risk_for_account",
    "evaluate_strategy_for_instrument",
    "execute_and_persist_backtest",
    "execute_and_persist_comparison",
    "execute_and_persist_scan",
    "execute_and_persist_walk_forward",
    "execute_paper_order",
    "generate_signals_for_instrument",
    "get_account",
    "get_account_by_name",
    "get_account_with_limits",
    "get_data_coverage",
    "get_open_position",
    "get_or_create_demo_account",
    "get_or_create_instrument",
    "get_or_create_strategy",
    "get_portfolio_summary",
    "get_research_run",
    "ingest_bars",
    "ingest_from_provider",
    "list_audit_logs",
    "list_corporate_actions",
    "list_ingestion_logs",
    "list_instrument_mappings",
    "list_journal_entries",
    "list_research_runs",
    "list_strategy_historical_performance",
    "load_candles_as_bars",
    "open_position",
    "record_audit",
    "record_corporate_actions",
    "record_execution",
    "record_journal_entry",
    "record_risk_decision",
    "record_signal",
    "register_instrument_mapping",
    "reset_demo_account",
    "run_paper_trading_workflow",
    "scan_instruments",
    "seed_available_strategies",
    "submit_paper_order",
    "summarize_provider_logs",
    "to_domain_limits",
    "update_order_status",
    "update_peak_equity",
    "update_risk_limits",
]
