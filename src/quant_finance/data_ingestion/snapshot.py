"""
Snapshots of whole option chains, saved as Parquet files.

Yahoo Finance only shows a chain as it is now, so a history of quotes has to be
collected as it happens. Each run writes one file per symbol:

    <directory>/options/symbol=SPX/date=2026-12-30/1545.parquet

with the date and time of the snapshot in New York. Files are never changed once
written, so they can be read while the next one is being collected.

Rows are stored as Yahoo sends them, including zero bids, so that cleaning rules
can be changed later without losing data.

Run it with:

    python -m quant_finance.data_ingestion.snapshot --directory DIR SPY ^SPX
"""

import argparse
import logging
import os
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from .exceptions import DataIngestionError, NoDataError
from .fetchers.options import OptionsFetcher

logger = logging.getLogger("quant_finance.data_ingestion.snapshot")

MARKET_TIME_ZONE = ZoneInfo("America/New_York")

# Yahoo sends these as whole numbers or, if any are missing, as decimals. One
# type for every file lets them be read together.
_COUNT_COLUMNS = ["Volume", "OpenInterest"]


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class SnapshotResult:
    """What one symbol's snapshot collected.

    Attributes:
        symbol: Ticker requested
        path: File written, or None if nothing was written because the market
            had not traded that day
        expiries: Number of expiries fetched successfully
        rows: Number of option quotes fetched
        failed_expiries: Expiries that could not be fetched
    """

    symbol: str
    path: Path | None
    expiries: int
    rows: int
    failed_expiries: list[str] = field(default_factory=list)


def _traded_on(chain: pd.DataFrame, day: datetime) -> bool:
    """Whether the underlying last traded on the New York date of `day`.

    Returns True if Yahoo gave no time, so that data is kept when in doubt.
    """
    latest = chain["UnderlyingTime"].max()
    if pd.isna(latest):
        return True
    return bool(latest.tz_convert(MARKET_TIME_ZONE).date() == day.date())


def snapshot_option_chains(
    symbol: str,
    directory: str | Path,
    fetcher: OptionsFetcher | None = None,
    clock: Callable[[], datetime] = _utc_now,
) -> SnapshotResult:
    """Fetch every expiry of a symbol's option chain and save it as Parquet.

    The file holds the columns of OptionsFetcher.fetch_option_chain for calls
    and puts, plus OptionType ("call" or "put") and SnapshotTime (UTC, when
    that expiry was fetched). An expiry that fails is recorded in the result
    and the rest are still saved. A second run in the same minute replaces the
    file.

    Nothing is written if the underlying has not traded on the current New York
    date: at weekends, on market holidays and before the open, Yahoo still
    returns the last session's chain.

    Args:
        symbol: Yahoo ticker, such as "SPY" or "^SPX"
        directory: Folder the files are written under
        fetcher: Fetcher to use (a new OptionsFetcher if None)
        clock: Returns the current time, with a time zone

    Returns:
        What was collected and where it was written

    Raises:
        NoDataError: If the symbol has no expiries, or none could be fetched
        FetchError: If the list of expiries cannot be fetched
    """
    fetcher = fetcher or OptionsFetcher()
    started = clock().astimezone(MARKET_TIME_ZONE)

    expiries = fetcher.get_available_expirations(symbol)
    chains: list[pd.DataFrame] = []
    failed: list[str] = []
    for expiry in expiries:
        try:
            calls, puts = fetcher.fetch_option_chain(symbol, expiry, use_cache=False)
        except DataIngestionError as error:
            logger.warning(f"{symbol} {expiry} not fetched: {error}")
            failed.append(expiry)
            continue
        chain = pd.concat(
            [calls.assign(OptionType="call"), puts.assign(OptionType="put")],
            ignore_index=True,
        )
        chains.append(chain.assign(SnapshotTime=clock().astimezone(UTC)))

    if not chains:
        raise NoDataError(f"No option chains fetched for {symbol}")

    snapshot = pd.concat(chains, ignore_index=True)
    snapshot[_COUNT_COLUMNS] = snapshot[_COUNT_COLUMNS].astype("float64")

    path = None
    if _traded_on(snapshot, started):
        path = (
            Path(directory)
            / "options"
            / f"symbol={symbol.lstrip('^')}"
            / f"date={started:%Y-%m-%d}"
            / f"{started:%H%M}.parquet"
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        # Written under another name first, so that a reader never sees half a
        # file
        partial = path.with_suffix(".tmp")
        snapshot.to_parquet(partial, index=False)
        os.replace(partial, path)

    return SnapshotResult(
        symbol=symbol,
        path=path,
        expiries=len(chains),
        rows=len(snapshot),
        failed_expiries=failed,
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Snapshot the symbols named on the command line.

    Args:
        argv: Arguments, without the program name (sys.argv if None)

    Returns:
        Exit code: 1 if any symbol or expiry could not be fetched, so that a
        scheduler can report it, and otherwise 0, including when the market had
        not traded and nothing was written
    """
    parser = argparse.ArgumentParser(description="Save option chains as Parquet.")
    parser.add_argument("symbols", nargs="+", help="Yahoo tickers, such as SPY ^SPX")
    parser.add_argument("--directory", required=True, help="folder to write under")
    args = parser.parse_args(argv)

    exit_code = 0
    for symbol in args.symbols:
        try:
            result = snapshot_option_chains(symbol, args.directory)
        except (DataIngestionError, OSError) as error:
            logger.error(f"{symbol}: snapshot failed: {error}")
            exit_code = 1
            continue

        destination = result.path or "nothing written, no trading today"
        logger.info(
            f"{symbol}: {result.rows} quotes from {result.expiries} expiries, "
            f"{len(result.failed_expiries)} failed: {destination}"
        )
        if result.failed_expiries:
            exit_code = 1
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
