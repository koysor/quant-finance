"""Tests for the OptionsDX converter. All quotes here are made up."""

import io
import zipfile
from datetime import UTC, date, datetime
from pathlib import Path

import duckdb
import pandas as pd
import pytest

from quant_finance.data_ingestion.optionsdx import (
    closed_days,
    convert_zip,
    main,
    read_quotes,
)

COLUMNS = [
    "QUOTE_UNIXTIME",
    "QUOTE_READTIME",
    "QUOTE_DATE",
    "UNDERLYING_LAST",
    "EXPIRE_DATE",
    "DTE",
    "C_DELTA",
    "C_GAMMA",
    "C_VEGA",
    "C_THETA",
    "C_RHO",
    "C_IV",
    "C_VOLUME",
    "C_LAST",
    "C_SIZE",
    "C_BID",
    "C_ASK",
    "STRIKE",
    "P_BID",
    "P_ASK",
    "P_SIZE",
    "P_LAST",
    "P_DELTA",
    "P_GAMMA",
    "P_VEGA",
    "P_THETA",
    "P_RHO",
    "P_IV",
    "P_VOLUME",
]


def vendor_row(quote_date: str, strike: float, **changes: str) -> dict[str, str]:
    """One made-up row, quoted at 16:00 New York time in winter."""
    quoted = datetime.fromisoformat(f"{quote_date}T21:00:00+00:00")
    row = dict.fromkeys(COLUMNS, "0.1")
    row |= {
        "QUOTE_UNIXTIME": str(int(quoted.timestamp())),
        "QUOTE_READTIME": f"{quote_date} 16:00",
        "QUOTE_DATE": quote_date,
        "UNDERLYING_LAST": "4000.5",
        "EXPIRE_DATE": "2023-03-17",
        "DTE": "30.0",
        "STRIKE": str(strike),
        "C_BID": "12.5",
        "C_ASK": "13.0",
        "C_SIZE": "3 x 14",
        "C_VOLUME": "",
        "P_BID": "0.0",
        "P_ASK": "0.05",
        "P_SIZE": "0 x 721",
    }
    return row | changes


def vendor_text(rows: list[dict[str, str]]) -> bytes:
    """Rows laid out as the vendor does: bracketed names, space after commas."""
    lines = [", ".join(f"[{column}]" for column in COLUMNS)]
    lines += [", ".join(row[column] for column in COLUMNS) for row in rows]
    return ("\n".join(lines) + "\n").encode()


def make_zip(path: Path, files: dict[str, bytes]) -> Path:
    """Write a zip holding the given files."""
    with zipfile.ZipFile(path, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return path


def test_each_row_becomes_a_call_and_a_put() -> None:
    quotes = read_quotes(io.BytesIO(vendor_text([vendor_row("2023-02-15", 4000)])))

    call, put = quotes.to_dict("records")
    assert (call["OptionType"], put["OptionType"]) == ("call", "put")
    assert (call["Bid"], call["Ask"], call["BidSize"], call["AskSize"]) == (
        12.5,
        13.0,
        3,
        14,
    )
    assert (put["Bid"], put["BidSize"], put["AskSize"]) == (0.0, 0, 721)
    assert pd.isna(call["Volume"])
    assert call["Strike"] == put["Strike"] == 4000
    assert call["Expiration"] == "2023-03-17"
    assert call["SnapshotTime"] == datetime(2023, 2, 15, 21, tzinfo=UTC)


def test_missing_column_is_named() -> None:
    with pytest.raises(ValueError, match="STRIKE"):
        read_quotes(io.BytesIO(b"[QUOTE_DATE]\n2023-02-15\n"))


def test_writes_one_file_per_date_readable_with_duckdb(tmp_path: Path) -> None:
    rows = [
        vendor_row("2023-02-15", 4000),
        vendor_row("2023-02-15", 4100),
        vendor_row("2023-02-16", 4000),
    ]
    source = make_zip(
        tmp_path / "raw.zip", {"raw/x/spx_eod_202302.txt": vendor_text(rows)}
    )

    total, failed = convert_zip(source, tmp_path)

    assert (total.dates, total.rows, failed) == (2, 6, [])
    folder = tmp_path / "options_history" / "symbol=SPX"
    assert sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*.*")) == [
        "date=2023-02-15/1600.parquet",
        "date=2023-02-16/1600.parquet",
    ]
    counts = duckdb.sql(
        f"SELECT symbol, date, count(*) FROM read_parquet('{folder}/**/*.parquet', "
        "hive_partitioning=true) GROUP BY ALL ORDER BY ALL"
    ).fetchall()
    assert counts == [
        ("SPX", date(2023, 2, 15), 4),
        ("SPX", date(2023, 2, 16), 2),
    ]


def test_drops_holidays_and_empties_negative_volatility(tmp_path: Path) -> None:
    rows = [
        vendor_row("2023-02-17", 4000, C_IV="-0.5", P_IV=""),
        vendor_row("2023-02-20", 4000),  # Presidents' Day
    ]
    source = make_zip(tmp_path / "raw.zip", {"a.txt": vendor_text(rows)})

    total, _ = convert_zip(source, tmp_path)

    assert total.closed_dates == (date(2023, 2, 20),)
    assert (total.rows, total.negative_volatilities) == (2, 1)
    written = pd.read_parquet(next(tmp_path.rglob("*.parquet")))
    assert written["ImpliedVolatility"].isna().all()


def test_a_bad_file_does_not_stop_the_others(tmp_path: Path) -> None:
    source = make_zip(
        tmp_path / "raw.zip",
        {
            "bad.txt": b"not,a,quote,file\n",
            "good.txt": vendor_text([vendor_row("2023-02-15", 4000)]),
        },
    )

    total, failed = convert_zip(source, tmp_path)

    assert (total.rows, failed) == (2, ["bad.txt"])
    assert main([str(source), "--directory", str(tmp_path)]) == 1


def test_command_succeeds_and_can_be_run_again(tmp_path: Path) -> None:
    source = make_zip(
        tmp_path / "raw.zip",
        {"a.txt": vendor_text([vendor_row("2023-02-15", 4000)])},
    )
    arguments = [str(source), "--directory", str(tmp_path)]

    assert main(arguments) == 0
    assert main(arguments) == 0
    assert len(list(tmp_path.rglob("*.parquet"))) == 1


@pytest.mark.parametrize("files", [{"notes.md": b"empty"}, None])
def test_command_fails_without_data(
    tmp_path: Path, files: dict[str, bytes] | None
) -> None:
    source = tmp_path / "raw.zip"
    if files:
        make_zip(source, files)

    assert main([str(source), "--directory", str(tmp_path)]) == 1


def test_closed_days_match_the_exchange_calendar_for_2022() -> None:
    # As published by the New York Stock Exchange. New Year's Day fell on a
    # Saturday, so it was not observed.
    assert closed_days(date(2022, 1, 1), date(2022, 12, 31)) == {
        date(2022, 1, 17),
        date(2022, 2, 21),
        date(2022, 4, 15),
        date(2022, 5, 30),
        date(2022, 6, 20),
        date(2022, 7, 4),
        date(2022, 9, 5),
        date(2022, 11, 24),
        date(2022, 12, 26),
    }


def test_special_closures_are_included() -> None:
    assert closed_days(date(2012, 10, 29), date(2012, 10, 30)) == {
        date(2012, 10, 29),
        date(2012, 10, 30),
    }
