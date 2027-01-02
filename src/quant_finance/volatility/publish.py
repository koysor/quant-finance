"""
Work out the smiles of chosen dates and save them for the web app.

The app runs on a small server without the quote history, so the work is done
beforehand. The history is licensed data, so only volatilities and forwards are
saved, not prices, sizes or volumes.

Run it with:

    python -m quant_finance.volatility.publish 2023-03-15
"""

import argparse
import logging
from collections.abc import Sequence
from datetime import date
from pathlib import Path

import pandas as pd

from .chain import volatility_smiles
from .surface import DEFAULT_FOLDER

logger = logging.getLogger(__name__)

DEFAULT_HISTORY = (
    Path.home() / "data" / "quant-finance" / "options_history" / "symbol=SPX"
)

PUBLISHED_COLUMNS = [
    "Expiration",
    "YearsToExpiry",
    "Forward",
    "Strike",
    "LogMoneyness",
    "BidVolatility",
    "ImpliedVolatility",
    "AskVolatility",
]


def publish_date(history: Path, output: Path, quote_date: date) -> Path:
    """Save one date's smiles as <output>/YYYY-MM-DD.csv.

    Args:
        history: Folder of one symbol's history, holding date=YYYY-MM-DD folders
        output: Folder to write to, created if needed
        quote_date: Date to publish

    Returns:
        The file written

    Raises:
        FileNotFoundError: If the history has no quotes for the date
        ValueError: If no smile can be built from them
    """
    files = sorted((history / f"date={quote_date.isoformat()}").glob("*.parquet"))
    if not files:
        raise FileNotFoundError(f"No quotes for {quote_date} under {history}")
    smiles = volatility_smiles(pd.read_parquet(files[-1]))

    output.mkdir(parents=True, exist_ok=True)
    path = output / f"{quote_date.isoformat()}.csv"
    smiles[PUBLISHED_COLUMNS].to_csv(path, index=False, float_format="%.6g")
    return path


def main(argv: Sequence[str] | None = None) -> int:
    """Publish the dates named on the command line.

    Args:
        argv: Arguments, without the program name (sys.argv if None)

    Returns:
        Exit code: 1 if any date could not be published, otherwise 0
    """
    parser = argparse.ArgumentParser(description="Save smiles for the web app.")
    parser.add_argument("dates", nargs="+", type=date.fromisoformat)
    parser.add_argument("--history", type=Path, default=DEFAULT_HISTORY)
    parser.add_argument("--output", type=Path, default=DEFAULT_FOLDER)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    exit_code = 0
    for quote_date in args.dates:
        try:
            path = publish_date(args.history, args.output, quote_date)
        except (FileNotFoundError, ValueError) as error:
            logger.error(f"{quote_date}: {error}")
            exit_code = 1
        else:
            logger.info(f"{quote_date}: written to {path}")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
