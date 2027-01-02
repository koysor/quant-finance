"""
Turn one day's option quotes into an implied volatility smile for each expiry.

The forward price and discount factor of each expiry come from the quotes
themselves, through put-call parity for European options:

    C - P = D * (F - K)

so no spot price, interest rate or dividend forecast is needed. This matters for
index snapshots, where the index level can be delayed behind the quotes.

Each strike then uses its out-of-the-money option (the put below the forward,
the call at or above it), which is usually the more tightly quoted of the two.

Only European options satisfy the parity above, so use index options such as
SPX, not American options such as SPY.
"""

import logging
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.stats import theilslopes

from quant_finance.pricing.black_scholes import OptionType, implied_volatility

logger = logging.getLogger(__name__)

# Strikes this close to the money, as a fraction, are used to fit the forward
NEAR_MONEY_BAND = 0.05
# Fewest call and put pairs that a forward is fitted to
MINIMUM_PAIRS = 5
# Quote noise can put a short expiry's discount factor just above 1
MAXIMUM_DISCOUNT = 1.01

# Expiry is taken to be the New York close. AM-settled contracts stop trading a
# little earlier, which matters only in the last days of their life.
_EXPIRY_TIME = pd.Timedelta(hours=16)
_MARKET_TIME_ZONE = "America/New_York"
_DAYS_PER_YEAR = 365.0

_REQUIRED_COLUMNS = (
    "Expiration",
    "Strike",
    "OptionType",
    "Bid",
    "Ask",
    "SnapshotTime",
)


@dataclass(frozen=True)
class Forward:
    """The forward price and discount factor implied by one expiry's quotes.

    Attributes:
        forward: Forward price F, in the currency of the strikes
        discount: Discount factor D to expiry
        pairs: Number of strikes the estimate was fitted to
    """

    forward: float
    discount: float
    pairs: int


def clean_quotes(quotes: pd.DataFrame) -> pd.DataFrame:
    """Keep two-sided quotes and add their mid price.

    A quote is dropped if its bid is not above zero or its ask is below its bid.

    Args:
        quotes: One row per contract, with at least Bid and Ask

    Returns:
        The rows kept, with a Mid column
    """
    two_sided = quotes[(quotes["Bid"] > 0) & (quotes["Ask"] >= quotes["Bid"])]
    return two_sided.assign(Mid=(two_sided["Bid"] + two_sided["Ask"]) / 2)


def implied_forward(quotes: pd.DataFrame) -> Forward:
    """Estimate the forward and discount factor of one expiry from parity.

    A line is fitted to C - P against strike, near the money: its slope is -D
    and it crosses zero at F. The Theil-Sen fit (the median of the slopes
    between every pair of points) is used so that a few bad quotes do not move
    the estimate.

    Args:
        quotes: Cleaned quotes of one expiry, with Strike, OptionType and Mid

    Returns:
        The forward, discount factor and number of strikes used

    Raises:
        ValueError: If there are too few strikes with both a call and a put, or
            the fitted discount factor is not a believable one
    """
    mids = quotes.pivot(index="Strike", columns="OptionType", values="Mid")
    if not {"call", "put"} <= set(mids.columns):
        raise ValueError("Quotes hold only calls or only puts")
    difference = (mids["call"] - mids["put"]).dropna()
    if difference.empty:
        raise ValueError("No strike has both a call and a put")

    # Call and put are closest in price at the money
    at_the_money = difference.abs().idxmin()
    strikes = difference.index.to_numpy(dtype=np.float64)
    near = difference[np.abs(strikes / at_the_money - 1) <= NEAR_MONEY_BAND]
    if len(near) < MINIMUM_PAIRS:
        raise ValueError(f"Only {len(near)} strikes near the money have both sides")

    slope, intercept, _, _ = theilslopes(near.to_numpy(), near.index.to_numpy())
    discount = -float(slope)
    if not 0 < discount <= MAXIMUM_DISCOUNT:
        raise ValueError(f"Fitted discount factor {discount:.4f} is not believable")
    return Forward(float(intercept) / discount, discount, len(near))


def years_to_expiry(expiration: pd.Series, quoted: pd.Series) -> pd.Series:
    """Time from each quote to the New York close on its expiry date.

    Args:
        expiration: Expiry dates as YYYY-MM-DD
        quoted: Quote times, with a time zone

    Returns:
        Years, counting 365 calendar days to a year
    """
    close = (pd.to_datetime(expiration, format="%Y-%m-%d") + _EXPIRY_TIME).dt
    left = close.tz_localize(_MARKET_TIME_ZONE) - quoted
    return left / pd.Timedelta(days=_DAYS_PER_YEAR)


def volatility_smiles(quotes: pd.DataFrame) -> pd.DataFrame:
    """Implied volatility at each strike of each expiry, from one day's quotes.

    An expiry is left out, with a log message, if it has already closed or its
    forward cannot be estimated. A volatility is NaN where the price is outside
    the no-arbitrage bounds.

    Args:
        quotes: One row per contract from a single snapshot, with Expiration,
            Strike, OptionType ("call" or "put"), Bid, Ask and SnapshotTime

    Returns:
        One row per out-of-the-money quote, sorted by expiry and strike, with
        Expiration, YearsToExpiry, Forward, Discount, Strike, LogMoneyness
        ln(K / F), OptionType, Bid, Mid, Ask, and BidVolatility,
        ImpliedVolatility (of the mid) and AskVolatility as decimals per year

    Raises:
        ValueError: If a column is missing, the quotes span more than one day,
            or no expiry can be used
    """
    missing = [column for column in _REQUIRED_COLUMNS if column not in quotes]
    if missing:
        raise ValueError(f"Missing columns: {', '.join(missing)}")
    days = quotes["SnapshotTime"].dt.tz_convert(_MARKET_TIME_ZONE).dt.date
    if days.nunique() > 1:
        raise ValueError("Quotes come from more than one day")

    cleaned = clean_quotes(quotes)
    cleaned = cleaned.assign(
        YearsToExpiry=years_to_expiry(cleaned["Expiration"], cleaned["SnapshotTime"])
    )
    smiles = []
    for expiration, chain in cleaned[cleaned["YearsToExpiry"] > 0].groupby(
        "Expiration"
    ):
        try:
            estimate = implied_forward(chain)
        except ValueError as error:
            logger.info(f"{expiration} left out: {error}")
            continue
        smiles.append(_smile(chain, estimate))

    if not smiles:
        raise ValueError("No expiry has enough quotes to estimate a forward")
    return pd.concat(smiles, ignore_index=True)


def _smile(chain: pd.DataFrame, estimate: Forward) -> pd.DataFrame:
    """Volatilities of one expiry's out-of-the-money quotes."""
    forward, discount = estimate.forward, estimate.discount
    below = chain["Strike"] < forward
    sides: tuple[tuple[OptionType, pd.Series], ...] = (
        ("put", below),
        ("call", ~below),
    )
    parts = []
    for option_type, on_this_side in sides:
        out = chain[(chain["OptionType"] == option_type) & on_this_side]
        if out.empty:
            continue
        volatilities = {
            column: np.atleast_1d(
                # Black's formula: price on the forward, then discount
                implied_volatility(
                    out[price].to_numpy() / discount,
                    forward,
                    out["Strike"].to_numpy(),
                    out["YearsToExpiry"].to_numpy(),
                    0.0,
                    option_type=option_type,
                )
            )
            for column, price in (
                ("BidVolatility", "Bid"),
                ("ImpliedVolatility", "Mid"),
                ("AskVolatility", "Ask"),
            )
        }
        parts.append(out.assign(**volatilities))

    smile = pd.concat(parts).sort_values("Strike")
    smile = smile.assign(
        Forward=forward,
        Discount=discount,
        LogMoneyness=np.log(smile["Strike"] / forward),
    )
    return smile[
        [
            "Expiration",
            "YearsToExpiry",
            "Forward",
            "Discount",
            "Strike",
            "LogMoneyness",
            "OptionType",
            "Bid",
            "Mid",
            "Ask",
            "BidVolatility",
            "ImpliedVolatility",
            "AskVolatility",
        ]
    ]
