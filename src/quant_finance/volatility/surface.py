"""
Put the smiles of one day side by side as a volatility surface.

Interpolation is linear in total variance

    w = sigma^2 * T

first along log-moneyness y = ln(K / F) within each expiry, then along time
between expiries. This only joins the quotes up: it is not a fitted model, and
nothing checks the result for arbitrage. Nothing is extrapolated, so the surface
is NaN beyond the quoted strikes and expiries.

The functions that read files take published smiles, as written by
`quant_finance.volatility.publish`.
"""

import os
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from numpy.typing import ArrayLike, NDArray

# Environment variable naming the folder of published smiles
FOLDER_VARIABLE = "VOLATILITY_DATA_DIR"
DEFAULT_FOLDER = Path.home() / "data" / "quant-finance" / "volatility"

_DAYS_PER_YEAR = 365.0


def published_folder() -> Path:
    """The folder published smiles are read from.

    Returns:
        The folder named by VOLATILITY_DATA_DIR, or DEFAULT_FOLDER
    """
    return Path(os.environ.get(FOLDER_VARIABLE) or DEFAULT_FOLDER)


def published_dates(folder: Path) -> list[date]:
    """Quote dates that have published smiles.

    Args:
        folder: Folder of files named YYYY-MM-DD.csv

    Returns:
        The dates in order, empty if the folder does not exist
    """
    return sorted(date.fromisoformat(path.stem) for path in folder.glob("*.csv"))


def load_smiles(folder: Path, quote_date: date) -> pd.DataFrame:
    """Read the published smiles of one date.

    Args:
        folder: Folder of published smiles
        quote_date: Date to read

    Returns:
        One row per strike and expiry, as written by the publish command

    Raises:
        FileNotFoundError: If the date has not been published
    """
    return pd.read_csv(folder / f"{quote_date.isoformat()}.csv")


def smile_volatility(
    smile: pd.DataFrame, log_moneyness: ArrayLike
) -> NDArray[np.float64]:
    """Read one expiry's smile at chosen log-moneyness values.

    Args:
        smile: Rows of one expiry, with LogMoneyness, ImpliedVolatility and
            YearsToExpiry
        log_moneyness: Values of ln(K / F) to read

    Returns:
        Annualised implied volatilities as decimals, NaN outside the quotes

    Raises:
        ValueError: If the smile has no volatilities
    """
    quoted = smile.dropna(subset=["ImpliedVolatility"]).sort_values("LogMoneyness")
    if quoted.empty:
        raise ValueError("The smile has no implied volatilities")
    years = quoted["YearsToExpiry"].iloc[0]
    variance = np.interp(
        np.asarray(log_moneyness, dtype=np.float64),
        quoted["LogMoneyness"].to_numpy(),
        quoted["ImpliedVolatility"].to_numpy() ** 2 * years,
        left=np.nan,
        right=np.nan,
    )
    return np.asarray(np.sqrt(variance / years), dtype=np.float64)


def volatility_grid(
    smiles: pd.DataFrame, log_moneyness: ArrayLike, days: ArrayLike
) -> NDArray[np.float64]:
    """Implied volatility on a grid of log-moneyness and days to expiry.

    Args:
        smiles: One day's smiles, as returned by load_smiles
        log_moneyness: Values of ln(K / F), the columns of the grid
        days: Calendar days to expiry, the rows of the grid

    Returns:
        Annualised implied volatilities as decimals, one row per value of days
        and one column per value of log_moneyness. NaN where the quotes on
        either side do not reach.

    Raises:
        ValueError: If days are not positive, or the smiles are empty
    """
    moneyness = np.asarray(log_moneyness, dtype=np.float64)
    years = np.asarray(days, dtype=np.float64) / _DAYS_PER_YEAR
    if np.any(years <= 0):
        raise ValueError("Days to expiry must be positive")
    if smiles.empty:
        raise ValueError("There are no smiles")

    expiries = sorted(
        (smile["YearsToExpiry"].iloc[0], smile)
        for _, smile in smiles.groupby("Expiration")
    )
    times = np.array([time for time, _ in expiries])
    variance = np.array(
        [smile_volatility(smile, moneyness) ** 2 * time for time, smile in expiries]
    )
    grid = np.column_stack(
        [
            np.interp(years, times, column, left=np.nan, right=np.nan)
            for column in variance.T
        ]
    )
    return np.asarray(np.sqrt(grid / years[:, np.newaxis]), dtype=np.float64)
