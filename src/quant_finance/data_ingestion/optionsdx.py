"""
Convert OptionsDX end-of-day option quotes into Parquet files.

The vendor's download is a zip of monthly text files with one row per expiry
and strike, holding the call and the put side by side. This writes one row per
contract, in one file per quote date:

    <directory>/options_history/symbol=SPX/date=2023-03-15/1600.parquet

with the date and time of the quotes in New York. Column names match those of
`snapshot` where the fields match. There is no open interest or contract
symbol, and the Greeks and implied volatility are the vendor's.

Two things are changed on the way in, and both are logged:

- rows dated when the New York Stock Exchange was closed are dropped
- negative implied volatilities, which are impossible, are left empty

Quotes are otherwise kept as supplied, including zero bids. The zip is read in
place, never extracted.

The data is licensed by the vendor, so keep the files out of the repository.

Run it with:

    python -m quant_finance.data_ingestion.optionsdx raw.zip --directory DIR
"""

import argparse
import logging
import os
import zipfile
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import IO

import pandas as pd
from pandas.tseries.holiday import (
    AbstractHolidayCalendar,
    GoodFriday,
    Holiday,
    USLaborDay,
    USMartinLutherKingJr,
    USMemorialDay,
    USPresidentsDay,
    USThanksgivingDay,
    nearest_workday,
    sunday_to_monday,
)

logger = logging.getLogger("quant_finance.data_ingestion.optionsdx")

# Days the exchange closed outside its holiday rules
SPECIAL_CLOSURES = {
    date(2012, 10, 29),  # Hurricane Sandy
    date(2012, 10, 30),  # Hurricane Sandy
    date(2018, 12, 5),  # Mourning for President George H. W. Bush
    date(2025, 1, 9),  # Mourning for President Carter
}


# pandas is untyped here, so mypy cannot check the base class
class _ExchangeHolidays(AbstractHolidayCalendar):  # type: ignore[misc]
    """The New York Stock Exchange's regular full-day holidays."""

    rules = [
        # A New Year's Day on a Saturday is not moved to the Friday
        Holiday("New Year's Day", month=1, day=1, observance=sunday_to_monday),
        USMartinLutherKingJr,
        USPresidentsDay,
        GoodFriday,
        USMemorialDay,
        Holiday(
            "Juneteenth",
            month=6,
            day=19,
            start_date="2022-01-01",
            observance=nearest_workday,
        ),
        Holiday("Independence Day", month=7, day=4, observance=nearest_workday),
        USLaborDay,
        USThanksgivingDay,
        Holiday("Christmas Day", month=12, day=25, observance=nearest_workday),
    ]


# Vendor columns that are the same for the call and the put of a row
_SHARED_COLUMNS = {
    "STRIKE": "Strike",
    "UNDERLYING_LAST": "UnderlyingPrice",
    "DTE": "DaysToExpiry",
}

# Vendor columns given separately for each side, after a "C_" or "P_" prefix
_SIDE_COLUMNS = {
    "LAST": "Last",
    "BID": "Bid",
    "ASK": "Ask",
    "VOLUME": "Volume",
    "IV": "ImpliedVolatility",
    "DELTA": "Delta",
    "GAMMA": "Gamma",
    "VEGA": "Vega",
    "THETA": "Theta",
    "RHO": "Rho",
}

_REQUIRED_COLUMNS = (
    ["QUOTE_UNIXTIME", "QUOTE_READTIME", "QUOTE_DATE", "EXPIRE_DATE"]
    + list(_SHARED_COLUMNS)
    + [f"{side}_{name}" for side in "CP" for name in [*_SIDE_COLUMNS, "SIZE"]]
)


@dataclass(frozen=True)
class ConversionResult:
    """What one vendor file, or a whole zip, produced.

    Attributes:
        dates: Number of quote dates written
        rows: Number of contracts written
        closed_dates: Quote dates dropped because the exchange was closed
        negative_volatilities: Implied volatilities left empty for being negative
    """

    dates: int = 0
    rows: int = 0
    closed_dates: tuple[date, ...] = ()
    negative_volatilities: int = 0

    def __add__(self, other: ConversionResult) -> ConversionResult:
        return ConversionResult(
            self.dates + other.dates,
            self.rows + other.rows,
            self.closed_dates + other.closed_dates,
            self.negative_volatilities + other.negative_volatilities,
        )


def closed_days(first: date, last: date) -> set[date]:
    """Weekdays on which the New York Stock Exchange did not open.

    Args:
        first: First date of the range
        last: Last date of the range, included

    Returns:
        Holidays and special closures between the two dates
    """
    holidays = _ExchangeHolidays().holidays(pd.Timestamp(first), pd.Timestamp(last))
    special = {day for day in SPECIAL_CLOSURES if first <= day <= last}
    # A Saturday New Year's Day stays on the Saturday, so leave out weekends
    return {day.date() for day in holidays if day.weekday() < 5} | special


def read_quotes(source: IO[bytes]) -> pd.DataFrame:
    """Read one vendor file into one row per contract.

    Args:
        source: An OptionsDX end-of-day text file, opened in binary mode

    Returns:
        Calls then puts, with OptionType ("call" or "put"), Expiration
        (YYYY-MM-DD), SnapshotTime (UTC, when quoted), QuoteDate and QuoteTime
        (New York), and the prices, sizes and vendor Greeks

    Raises:
        ValueError: If a column is missing or a value cannot be read
    """
    wide = pd.read_csv(source, skipinitialspace=True, low_memory=False)
    wide.columns = wide.columns.str.strip(" []")
    missing = [column for column in _REQUIRED_COLUMNS if column not in wide.columns]
    if missing:
        raise ValueError(f"Missing columns: {', '.join(missing)}")

    read_time = pd.to_datetime(wide["QUOTE_READTIME"], format="%Y-%m-%d %H:%M")
    shared = pd.DataFrame(
        {
            "QuoteDate": pd.to_datetime(wide["QUOTE_DATE"], format="%Y-%m-%d").dt.date,
            "QuoteTime": read_time.dt.strftime("%H%M"),
            "SnapshotTime": pd.to_datetime(wide["QUOTE_UNIXTIME"], unit="s", utc=True),
            "Expiration": wide["EXPIRE_DATE"].astype(str),
            **{
                name: pd.to_numeric(wide[column]).astype("float64")
                for column, name in _SHARED_COLUMNS.items()
            },
        }
    )

    sides = []
    for prefix, option_type in (("C", "call"), ("P", "put")):
        # Sizes arrive as "bid size x ask size"
        sizes = (
            wide[f"{prefix}_SIZE"]
            .astype("string")
            .str.extract(r"^\s*(\d+)\s*x\s*(\d+)\s*$")
        )
        values = {
            name: pd.to_numeric(wide[f"{prefix}_{column}"]).astype("float64")
            for column, name in _SIDE_COLUMNS.items()
        }
        sides.append(
            shared.assign(
                OptionType=option_type,
                BidSize=pd.to_numeric(sizes[0]).astype("float64"),
                AskSize=pd.to_numeric(sizes[1]).astype("float64"),
                **values,
            )
        )
    return pd.concat(sides, ignore_index=True)


def _write_dates(
    quotes: pd.DataFrame, directory: Path, symbol: str
) -> ConversionResult:
    """Clean the quotes of one vendor file and write a file for each date."""
    first, last = quotes["QuoteDate"].min(), quotes["QuoteDate"].max()
    closed = sorted(closed_days(first, last) & set(quotes["QuoteDate"]))
    quotes = quotes[~quotes["QuoteDate"].isin(closed)]

    negative = quotes["ImpliedVolatility"] < 0
    quotes = quotes.assign(ImpliedVolatility=quotes["ImpliedVolatility"].mask(negative))

    dates = 0
    for (quote_date, quote_time), day in quotes.groupby(["QuoteDate", "QuoteTime"]):
        path = (
            directory
            / "options_history"
            / f"symbol={symbol}"
            / f"date={quote_date:%Y-%m-%d}"
            / f"{quote_time}.parquet"
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        # Written under another name first, so that a reader never sees half a
        # file
        partial = path.with_suffix(".tmp")
        day.drop(columns=["QuoteDate", "QuoteTime"]).to_parquet(partial, index=False)
        os.replace(partial, path)
        dates += 1

    return ConversionResult(dates, len(quotes), tuple(closed), int(negative.sum()))


def convert_zip(
    zip_path: str | Path, directory: str | Path, symbol: str = "SPX"
) -> tuple[ConversionResult, list[str]]:
    """Convert every text file in an OptionsDX zip to Parquet.

    A file that cannot be read is logged and reported, and the rest are still
    converted. Running again replaces the files.

    Args:
        zip_path: Zip of monthly text files, in any folder structure inside it
        directory: Folder the Parquet files are written under
        symbol: Underlying the quotes are for, used in the path; the vendor
            files do not name it

    Returns:
        Totals for what was written, and the names of the files that failed

    Raises:
        ValueError: If the zip holds no text files
        OSError: If the zip cannot be opened or a file cannot be written
        zipfile.BadZipFile: If it is not a zip
    """
    total = ConversionResult()
    failed: list[str] = []
    with zipfile.ZipFile(zip_path) as archive:
        names = sorted(
            (name for name in archive.namelist() if name.endswith(".txt")),
            key=lambda name: name.rsplit("/", 1)[-1],
        )
        if not names:
            raise ValueError(f"No text files in {zip_path}")

        for name in names:
            try:
                with archive.open(name) as source:
                    quotes = read_quotes(source)
            except (ValueError, zipfile.BadZipFile) as error:
                logger.error(f"{name} not converted: {error}")
                failed.append(name)
                continue
            result = _write_dates(quotes, Path(directory), symbol)
            logger.info(f"{name}: {result.rows} contracts, {result.dates} dates")
            total += result
    return total, failed


def main(argv: Sequence[str] | None = None) -> int:
    """Convert the zip named on the command line.

    Args:
        argv: Arguments, without the program name (sys.argv if None)

    Returns:
        Exit code: 1 if anything could not be converted, otherwise 0
    """
    parser = argparse.ArgumentParser(
        description="Convert OptionsDX end-of-day option quotes to Parquet."
    )
    parser.add_argument("zip_path", help="zip of the vendor's monthly text files")
    parser.add_argument("--directory", required=True, help="folder to write under")
    parser.add_argument("--symbol", default="SPX", help="underlying (default SPX)")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    try:
        total, failed = convert_zip(args.zip_path, args.directory, args.symbol)
    except (ValueError, OSError, zipfile.BadZipFile) as error:
        logger.error(f"Conversion failed: {error}")
        return 1

    closed = ", ".join(str(day) for day in total.closed_dates) or "none"
    logger.info(
        f"{total.rows} contracts on {total.dates} dates written\n"
        f"Dropped, exchange closed: {closed}\n"
        f"Negative implied volatilities emptied: {total.negative_volatilities}\n"
        f"Files failed: {len(failed)}"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
