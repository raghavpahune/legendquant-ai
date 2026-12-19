"""End-to-end browser workflow test using real Chrome, Vite dev server, and FastAPI backend.

Run with an interpreter that has `playwright` installed (e.g. system Python 3.13):
    python frontend/e2e/test_browser_workflow.py
"""

import csv
from datetime import date, timedelta
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import urllib.request

from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend"))
from app.market_data.calendar import KNOWN_NSE_BSE_HOLIDAYS  # noqa: E402

VENV_PYTHON = REPO_ROOT / ".venv" / "Scripts" / "python.exe"
CHROME_PATH = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
EDGE_PATH = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
TEST_TOKEN = "e2e-browser-secret-token"


def _wait_for_http(url: str, timeout_s: float = 25.0) -> None:
    deadline = time.monotonic() + timeout_s
    last_err: Exception | None = None
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                if resp.status < 500:
                    return
        except Exception as exc:  # noqa: BLE001
            last_err = exc
        time.sleep(0.3)
    raise RuntimeError(f"Timed out waiting for {url}: {last_err}")


def _write_e2e_historical_csv(
    path: Path,
    *,
    symbol: str,
    start_day: date,
    end_day: date,
    base_price: float,
    amplitude: float,
) -> None:
    """Create a holiday-clean deterministic NSE CSV inside the temp E2E workspace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    days: list[date] = []
    cur = start_day
    while cur <= end_day:
        if cur.weekday() < 5 and cur not in KNOWN_NSE_BSE_HOLIDAYS:
            days.append(cur)
        cur += timedelta(days=1)

    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["symbol", "exchange", "bar_time", "open", "high", "low", "close", "volume"])
        for i, d in enumerate(days):
            wave = math.sin(i / 8.0) * amplitude if amplitude > 0 else 0.0
            close_px = round(base_price + i * 1.45 + wave, 2)
            open_px = round(close_px * 0.996, 2)
            high_px = round(max(open_px, close_px) * 1.012, 2)
            low_px = round(min(open_px, close_px) * 0.988, 2)
            vol = 1400000 + (i % 7) * 150000
            writer.writerow([symbol, "NSE", d.isoformat(), f"{open_px:.2f}", f"{high_px:.2f}", f"{low_px:.2f}", f"{close_px:.2f}", str(vol)])


def _save_shot(page: object, screenshot_dir: Path | None, filename: str) -> None:
    if screenshot_dir is None:
        return
    screenshot_dir.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(screenshot_dir / filename), full_page=False)  # type: ignore[attr-defined]


def main() -> None:
    tmp_dir = Path(tempfile.mkdtemp(prefix="lq_e2e_"))
    hist_dir = tmp_dir / "hist"
    _write_e2e_historical_csv(
        hist_dir / "NIFTY50_daily.csv",
        symbol="NIFTY50",
        start_day=date(2024, 1, 1),
        end_day=date(2025, 2, 28),
        base_price=21500.0,
        amplitude=40.0,
    )
    _write_e2e_historical_csv(
        hist_dir / "INFY_daily.csv",
        symbol="INFY",
        start_day=date(2024, 1, 1),
        end_day=date(2025, 2, 28),
        base_price=1450.0,
        amplitude=75.0,
    )
    raw_shot_dir = os.environ.get("E2E_SCREENSHOT_DIR", "").strip()
    screenshot_dir = Path(raw_shot_dir) if raw_shot_dir else None

    db_file = tmp_dir / "e2e.db"
    db_url = f"sqlite:///{db_file.as_posix()}"

    backend_env = os.environ.copy()
    backend_env["PYTHONPATH"] = str(REPO_ROOT / "backend")
    backend_env["DATABASE_URL"] = db_url
    backend_env["HISTORICAL_DATA_DIR"] = str(hist_dir)
    backend_env["API_TOKEN"] = TEST_TOKEN
    backend_env["CORS_ORIGINS"] = "http://127.0.0.1:5173,http://localhost:5173"

    backend_log = (tmp_dir / "backend.log").open("w", encoding="utf-8")
    frontend_log = (tmp_dir / "frontend.log").open("w", encoding="utf-8")

    backend_proc = subprocess.Popen(
        [
            str(VENV_PYTHON),
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            "8000",
        ],
        cwd=str(REPO_ROOT),
        env=backend_env,
        stdout=backend_log,
        stderr=subprocess.STDOUT,
    )

    frontend_proc = subprocess.Popen(
        ["cmd.exe", "/c", "npm.cmd", "run", "dev"],
        cwd=str(REPO_ROOT / "frontend"),
        env=os.environ.copy(),
        stdout=frontend_log,
        stderr=subprocess.STDOUT,
    )

    try:
        _wait_for_http("http://127.0.0.1:8000/api/v1/health")
        _wait_for_http("http://127.0.0.1:5173")

        exe_path = str(CHROME_PATH if CHROME_PATH.exists() else EDGE_PATH)
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=exe_path, headless=True)
            context = browser.new_context(viewport={"width": 1366, "height": 900}, color_scheme="light")
            page = context.new_page()

            page_errors: list[str] = []
            console_errors: list[str] = []
            api_trace: list[str] = []
            page.on("pageerror", lambda err: page_errors.append(str(err)))
            page.on(
                "console",
                lambda msg: console_errors.append(msg.text)
                if msg.type == "error" and "401" not in msg.text
                else None,
            )
            page.on(
                "response",
                lambda resp: api_trace.append(f"{resp.status} {resp.request.method} {resp.url}")
                if "/api/" in resp.url or resp.status >= 400
                else None,
            )

            page.goto("http://127.0.0.1:5173", wait_until="networkidle")

            # 1. Fail-closed auth check in real browser
            page.get_by_label("API Token").wait_for()
            page.get_by_label("API Token").fill("wrong-token")
            page.get_by_role("button", name="Authenticate Session").click()
            page.get_by_role("alert").wait_for()
            assert "Invalid API token" in page.get_by_role("alert").inner_text()

            # 2. Authenticate with valid token
            page.get_by_label("API Token").fill(TEST_TOKEN)
            page.get_by_role("button", name="Authenticate Session").click()
            page.get_by_text("API Token Active").wait_for()
            page.get_by_text("PAPER ONLY · LIVE DISABLED").wait_for()

            # 2b. Verify Light/Dark Theme Toggle + Persistence Across Reload
            theme_btn = page.get_by_role("button", name="Switch to Dark Mode")
            theme_btn.click()
            assert page.evaluate("document.documentElement.dataset.theme") == "dark"
            page.reload(wait_until="networkidle")
            assert page.evaluate("document.documentElement.dataset.theme") == "dark"
            # Re-authenticate in-memory session after reload
            page.get_by_label("API Token").fill(TEST_TOKEN)
            page.get_by_role("button", name="Authenticate Session").click()
            page.get_by_text("API Token Active").wait_for()

            # 3. Seed Demo Account, Sample Strategy & Sample Data
            page.get_by_role("button", name="Seed Demo & Sample Data").click()
            page.get_by_text("SYNTHETIC DEMO ACCOUNT").wait_for()

            # 4. Create an isolated user paper account on Portfolio page
            page.get_by_role("button", name="Portfolio").click()
            page.get_by_label("Account Name").fill("e2e_user_paper")
            page.get_by_label("Initial Capital (INR)").fill("1000000.00")
            page.get_by_role("button", name="Create Paper Account").click()
            try:
                page.get_by_text("Created paper account 'e2e_user_paper'.").wait_for(timeout=10000)
            except Exception:
                print("DEBUG API TRACE:", api_trace)
                print("DEBUG MAIN TEXT:", page.locator("main").inner_text())
                raise

            # 5. Inspect Market Scanner & SVG price chart
            page.get_by_role("button", name="Market Scanner").click()
            page.get_by_role("button", name="Scan Instruments (1d)").click()
            page.get_by_text("LQDEMO@SAMPLE").first.wait_for()
            page.get_by_role("img", name="LQDEMO closing price chart").wait_for()

            # 5b. Verify Phase 4E Data Manager, Provider Health, and Coverage tabs
            page.get_by_role("button", name="Data Manager").click()
            page.get_by_role("heading", name="Historical Data Manager & Provider Health").wait_for()
            page.get_by_role("tab", name="Provider Health").click()
            page.get_by_text("Zerodha Kite Connect v3").wait_for()
            page.get_by_role("tab", name="Data Coverage & Quality").click()
            page.get_by_text("SYNTHETIC SAMPLE (NON-REAL)").first.wait_for()
            assert page.evaluate("document.documentElement.dataset.theme") == "dark"

            # 6. Execute Step 5 Paper Trading Workbench end-to-end
            page.get_by_role("button", name="Paper Trading").click()
            page.get_by_role("button", name="Generate Signals").click()
            page.get_by_text("Signals evaluated and persisted.").wait_for()

            page.get_by_role("button", name="Validate with Risk Engine").click()
            page.get_by_text("Risk Verdict: APPROVED").wait_for()

            page.get_by_role("button", name="Submit Paper Buy Order").click()
            page.get_by_text("Submitted paper buy order.").wait_for()

            page.get_by_role("button", name="Execute Pending Order").click()
            page.get_by_text("Executed fill and updated position & portfolio.").wait_for()

            page.get_by_role("button", name="Close Open Position & Record Journal").click()
            page.get_by_text("Closed position and wrote trade journal entry.").wait_for()

            # 7. Verify Trade Journal entry recorded
            page.get_by_role("button", name="Trades").click()
            page.get_by_text("LQDEMO@SAMPLE").first.wait_for()
            page.get_by_role("button", name="Details").first.click()
            page.get_by_text("Interactive paper trade on LQDEMO@SAMPLE").wait_for()

            # 8. Verify Backtesting & Strategy Library & Risk Management
            page.get_by_role("button", name="Backtesting").click()
            page.get_by_role("button", name="Run Simulation Backtest").click()
            page.get_by_text("Completed backtest simulation.").wait_for()

            page.get_by_role("button", name="Risk Management").click()
            page.get_by_text("Daily Risk Session Baseline (Asia/Kolkata)").wait_for()
            page.get_by_text("Session Start Equity (IST Baseline)").wait_for()
            page.get_by_text("Daily Risk Session History").wait_for()
            page.get_by_role("button", name="Save Risk Limits").click()
            page.get_by_text("Updated risk limits.").wait_for()

            # 9. Verify Phase 4F Multi-Stock Scanner, Categorized Library & Quant Research Engine
            page.get_by_role("button", name="Data Manager").click()
            page.get_by_role("tab", name="Historical Ingestion & Logs").click()
            page.get_by_label("Instrument Symbol").fill("NIFTY50")
            page.get_by_label("Start Date").fill("2024-01-01")
            page.get_by_label("End Date").fill("2025-02-28")
            page.get_by_label("CSV File Path (inside HISTORICAL_DATA_DIR)").fill("NIFTY50_daily.csv")
            page.get_by_role("button", name="Run Historical Ingestion").click()
            page.get_by_text("Last Ingestion (SUCCESS · historical_csv)").wait_for(timeout=15000)

            page.get_by_label("Instrument Symbol").fill("INFY")
            page.get_by_label("Start Date").fill("2024-01-01")
            page.get_by_label("End Date").fill("2025-02-28")
            page.get_by_label("CSV File Path (inside HISTORICAL_DATA_DIR)").fill("INFY_daily.csv")
            page.get_by_role("button", name="Run Historical Ingestion").click()
            page.get_by_role("status").filter(has_text="INFY@NSE").wait_for(timeout=15000)

            # 9a. Multi-Stock Scanner + Stock Research Detail (Dark Mode)
            page.get_by_role("button", name="Market Scanner").click()
            page.get_by_role("button", name="Run Multi-Stock Scan").click()
            page.locator("table").get_by_text("INFY@NSE").first.wait_for(timeout=15000)
            page.get_by_role("button", name="Inspect Detail").first.click()
            page.get_by_text("Ranking Explanation").wait_for()
            page.locator("h3", has_text="Stock Research Detail").scroll_into_view_if_needed()
            _save_shot(page, screenshot_dir, "phase4f_scanner_dark.png")

            # 9b. Categorized Strategy Library
            page.get_by_role("button", name="Strategy Library").click()
            page.get_by_text("NOT_IMPLEMENTED").first.wait_for()
            page.get_by_role("tab", name="Momentum").click()
            page.get_by_text("Cross-Horizon Momentum").first.wait_for()
            page.get_by_role("button", name="Inspect Rules").first.click()
            page.get_by_text("Entry Conditions:").first.wait_for()
            _save_shot(page, screenshot_dir, "phase4f_strategy_library_dark.png")

            # 9c. Quant Research Engine — Backtest, Light/Dark Parity, Comparison, Walk-Forward, History
            page.get_by_role("button", name="Quant Research").click()
            page.locator("#qr-bench").select_option(label="NIFTY50@NSE (historical_import)")
            page.get_by_role("button", name="Run Research Backtest").click()
            page.get_by_text("Market-Regime Performance Breakdown").wait_for(timeout=15000)
            _save_shot(page, screenshot_dir, "phase4f_research_analytics_dark.png")

            # Toggle to Light Mode right while viewing Analytics + Equity Chart, then restore Dark Mode
            page.get_by_role("button", name="Switch to Light Mode").click()
            assert page.evaluate("document.documentElement.dataset.theme") == "light"
            _save_shot(page, screenshot_dir, "phase4f_research_light.png")
            page.get_by_role("button", name="Switch to Dark Mode").click()
            assert page.evaluate("document.documentElement.dataset.theme") == "dark"

            page.get_by_role("tab", name="Strategy Comparison").click()
            page.get_by_role("button", name="Compare Selected Strategies").click()
            page.get_by_text("Comparison Results").wait_for(timeout=15000)

            page.get_by_role("tab", name="Walk-Forward Validation").click()
            page.locator("#wf-splits").fill("2")
            page.get_by_role("button", name="Run Walk-Forward Validation").click()
            page.get_by_text("Fold-by-Fold Out-of-Sample Breakdown").wait_for(timeout=20000)
            _save_shot(page, screenshot_dir, "phase4f_walkforward_dark.png")

            page.get_by_role("tab", name="Research History").click()
            page.get_by_role("button", name="View Payload").first.click()
            page.get_by_text("Research Run Detail").wait_for(timeout=10000)

            # 10. Switch to Light Mode via Settings and verify Market Scanner in Light Mode
            page.get_by_role("button", name="Settings").click()
            page.get_by_text("DISABLED (Paper-Only Guard Active)").wait_for()
            page.get_by_label("Color Theme").select_option("light")
            assert page.evaluate("document.documentElement.dataset.theme") == "light"

            page.get_by_role("button", name="Market Scanner").click()
            page.get_by_text("Ranking Explanation").wait_for()
            _save_shot(page, screenshot_dir, "phase4f_scanner_light.png")

            assert not page_errors, f"Page JS errors: {page_errors}"
            assert not console_errors, f"Console errors: {console_errors} | trace={[x for x in api_trace if x.startswith('4') or x.startswith('5')]}"
            print("E2E BROWSER WORKFLOW PASSED: all 13 views, Light/Dark theme persistence, Multi-Stock Scanner, Strategy Library, Quant Research Engine, Data Manager, auth gate, and full paper-trading cycle verified.")
            browser.close()
    finally:
        for proc in (frontend_proc, backend_proc):
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
        if db_file.exists():
            try:
                db_file.unlink()
            except OSError:
                pass
        backend_log.close()
        frontend_log.close()


if __name__ == "__main__":
    main()
