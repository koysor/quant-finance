"""Tests for the option chain snapshot, with Yahoo Finance faked."""

from datetime import UTC, datetime
from types import SimpleNamespace

import duckdb
import pandas as pd
import pytest

from quant_finance.data_ingestion import snapshot
from quant_finance.data_ingestion.base import fetcher as base_fetcher
from quant_finance.data_ingestion.config import DataIngestionConfig
from quant_finance.data_ingestion.exceptions import NoDataError
from quant_finance.data_ingestion.fetchers import options
from quant_finance.data_ingestion.utils import retry

EXPIRIES = ("2026-12-31", "2027-01-15")

# 15:45 in New York on Wednesday 30 December 2026
NOW = datetime(2026, 12, 30, 20, 45, tzinfo=UTC)
TRADED_TODAY = datetime(2026, 12, 30, 20, 30, tzinfo=UTC)
TRADED_YESTERDAY = datetime(2026, 12, 29, 21, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def no_sleep_and_fresh_limiters(monkeypatch):
    monkeypatch.setattr(retry.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(base_fetcher, "_shared_limiters", {})


@pytest.fixture
def fetcher(tmp_path):
    config = DataIngestionConfig(cache_dir=str(tmp_path / "cache"), max_retries=0)
    return options.OptionsFetcher(config)


def chain_side(volume):
    return pd.DataFrame(
        {
            "strike": [95.0, 100.0],
            "lastPrice": [7.0, 4.0],
            "bid": [0.0, 3.9],
            "ask": [7.2, 4.1],
            "volume": volume,
            "openInterest": [100, 200],
            "impliedVolatility": [0.25, 0.22],
        }
    )


def fake_yahoo(
    monkeypatch, traded=TRADED_TODAY, expiries=EXPIRIES, failing=(), volume=None
):
    """Replace yf.Ticker with one serving the same chain for each expiry."""
    underlying = {}
    if traded:
        underlying = {
            "regularMarketPrice": 101.5,
            "regularMarketTime": int(traded.timestamp()),
        }

    def option_chain(expiry):
        if expiry in failing:
            raise RuntimeError("502 Bad Gateway")
        return SimpleNamespace(
            calls=chain_side(volume or [10, 20]),
            puts=chain_side(volume or [10, 20]),
            underlying=underlying,
        )

    ticker = SimpleNamespace(options=expiries, option_chain=option_chain)
    monkeypatch.setattr(options.yf, "Ticker", lambda symbol: ticker)


def take(tmp_path, fetcher, symbol="^SPX", now=NOW):
    return snapshot.snapshot_option_chains(
        symbol, tmp_path, fetcher=fetcher, clock=lambda: now
    )


class TestSnapshotOptionChains:
    def test_writes_every_expiry_with_new_york_date_and_time(
        self, monkeypatch, tmp_path, fetcher
    ):
        fake_yahoo(monkeypatch)

        result = take(tmp_path, fetcher)

        expected = tmp_path / "options/symbol=SPX/date=2026-12-30/1545.parquet"
        assert result.path == expected
        assert (result.expiries, result.rows, result.failed_expiries) == (2, 8, [])
        saved = pd.read_parquet(expected)
        assert set(saved["Expiration"]) == set(EXPIRIES)
        assert saved["OptionType"].value_counts().to_dict() == {"call": 4, "put": 4}
        assert set(saved["UnderlyingPrice"]) == {101.5}
        assert set(saved["UnderlyingTime"]) == {pd.Timestamp(TRADED_TODAY)}
        assert set(saved["SnapshotTime"]) == {pd.Timestamp(NOW)}

    def test_keeps_quotes_with_no_bid(self, monkeypatch, tmp_path, fetcher):
        fake_yahoo(monkeypatch)

        saved = pd.read_parquet(take(tmp_path, fetcher).path)

        assert (saved["Bid"] == 0.0).sum() == 4

    def test_leaves_no_partial_file(self, monkeypatch, tmp_path, fetcher):
        fake_yahoo(monkeypatch)

        take(tmp_path, fetcher)

        assert not list(tmp_path.rglob("*.tmp"))

    def test_the_date_is_new_yorks_not_utcs(self, monkeypatch, tmp_path, fetcher):
        # 01:00 UTC on the 31st is still the evening of the 30th in New York
        fake_yahoo(monkeypatch)
        evening = datetime(2026, 12, 31, 1, 0, tzinfo=UTC)

        result = take(tmp_path, fetcher, now=evening)

        assert result.path.parent.name == "date=2026-12-30"
        assert result.path.name == "2000.parquet"

    def test_writes_nothing_if_the_market_has_not_traded_today(
        self, monkeypatch, tmp_path, fetcher
    ):
        fake_yahoo(monkeypatch, traded=TRADED_YESTERDAY)

        result = take(tmp_path, fetcher)

        assert result.path is None
        assert result.rows == 8
        assert not list(tmp_path.rglob("*.parquet"))

    def test_keeps_data_when_yahoo_gives_no_trade_time(
        self, monkeypatch, tmp_path, fetcher
    ):
        fake_yahoo(monkeypatch, traded=None)

        saved = pd.read_parquet(take(tmp_path, fetcher).path)

        assert saved["UnderlyingPrice"].isna().all()
        assert saved["UnderlyingTime"].isna().all()

    def test_saves_the_rest_when_one_expiry_fails(self, monkeypatch, tmp_path, fetcher):
        fake_yahoo(monkeypatch, failing=[EXPIRIES[0]])

        result = take(tmp_path, fetcher)

        assert result.failed_expiries == [EXPIRIES[0]]
        assert set(pd.read_parquet(result.path)["Expiration"]) == {EXPIRIES[1]}

    @pytest.mark.parametrize("failing, expiries", [(EXPIRIES, EXPIRIES), ((), ())])
    def test_raises_when_nothing_is_fetched(
        self, monkeypatch, tmp_path, fetcher, failing, expiries
    ):
        fake_yahoo(monkeypatch, failing=failing, expiries=expiries)

        with pytest.raises(NoDataError):
            take(tmp_path, fetcher)
        assert not list(tmp_path.rglob("*.parquet"))

    def test_files_from_different_days_can_be_queried_together(
        self, monkeypatch, tmp_path, fetcher
    ):
        fake_yahoo(monkeypatch)
        take(tmp_path, fetcher)
        next_day = datetime(2026, 12, 31, 20, 45, tzinfo=UTC)
        # A missing volume turns the whole column into decimals
        fake_yahoo(monkeypatch, traded=next_day, volume=[float("nan"), 20.0])
        take(tmp_path, fetcher, now=next_day)

        rows = duckdb.sql(
            "SELECT symbol, date::VARCHAR, count(*), sum(Volume) "
            f"FROM read_parquet('{tmp_path}/options/**/*.parquet', "
            "hive_partitioning=true) GROUP BY ALL ORDER BY ALL"
        ).fetchall()

        assert rows == [("SPX", "2026-12-30", 8, 120.0), ("SPX", "2026-12-31", 8, 80.0)]


class TestMain:
    @pytest.fixture
    def run(self, monkeypatch, tmp_path, fetcher):
        monkeypatch.setattr(snapshot, "OptionsFetcher", lambda: fetcher)

        def run(*symbols):
            return snapshot.main(["--directory", str(tmp_path), *symbols])

        return run

    def test_succeeds_when_the_market_is_closed(self, monkeypatch, run):
        # The real clock is used, so a fixed past trade date is never today
        fake_yahoo(monkeypatch, traded=datetime(2000, 1, 3, 21, 0, tzinfo=UTC))

        assert run("SPY") == 0

    def test_fails_when_an_expiry_is_missing(self, monkeypatch, run):
        fake_yahoo(monkeypatch, failing=[EXPIRIES[0]])

        assert run("SPY") == 1

    def test_one_failed_symbol_does_not_stop_the_others(
        self, monkeypatch, tmp_path, run
    ):
        fake_yahoo(monkeypatch, traded=None)
        ticker = options.yf.Ticker
        empty = SimpleNamespace(options=())
        monkeypatch.setattr(
            options.yf, "Ticker", lambda s: empty if s == "BAD" else ticker(s)
        )

        assert run("BAD", "SPY") == 1
        assert len(list(tmp_path.rglob("*.parquet"))) == 1
