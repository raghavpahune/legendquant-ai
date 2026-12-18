"""Tests for loading the labelled sample CSV fixture."""

from pathlib import Path

import pytest

from app.market_data.quality import series_issues
from app.market_data.sample import bars_to_frame, load_sample_bars


def test_load_sample_bars_reads_valid_fixture(sample_csv_path: Path) -> None:
    bars = load_sample_bars(sample_csv_path)
    assert len(bars) == 26
    assert all(bar.symbol == "LQDEMO" for bar in bars)
    assert all(bar.exchange == "SAMPLE" for bar in bars)
    assert all(bar.source == "sample_file" for bar in bars)
    assert series_issues(bars) == []

    frame = bars_to_frame(bars)
    assert len(frame) == 26


def test_load_sample_bars_rejects_missing_file(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_sample_bars(tmp_path / "missing.csv")


def test_load_sample_bars_rejects_non_sample_source(tmp_path: Path) -> None:
    csv_file = tmp_path / "bad_source.csv"
    csv_file.write_text(
        "symbol,exchange,timeframe,bar_time,open,high,low,close,volume,source\n"
        "LQDEMO,SAMPLE,1d,2024-01-01T09:15:00+05:30,100,101,99,100,1000,live_feed\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="sample_file"):
        load_sample_bars(csv_file)


def test_load_sample_bars_rejects_missing_columns_and_empty_rows(tmp_path: Path) -> None:
    bad_cols = tmp_path / "bad_cols.csv"
    bad_cols.write_text("symbol,close\nLQDEMO,100\n", encoding="utf-8")
    with pytest.raises(ValueError, match="columns"):
        load_sample_bars(bad_cols)

    empty_rows = tmp_path / "empty.csv"
    empty_rows.write_text(
        "symbol,exchange,timeframe,bar_time,open,high,low,close,volume,source\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="no bars"):
        load_sample_bars(empty_rows)
