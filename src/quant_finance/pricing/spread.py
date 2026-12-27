"""Credit spreads of a fixed-rate bond over a government zero curve.

- **G-spread:** the bond's yield less the government par yield of the same
  maturity.
- **Z-spread:** the constant added to every zero rate on the curve at which the
  discounted payments equal the dirty price.
- **Spread DV01:** the fall in price for a one basis point rise in the
  Z-spread.

Zero rates and the Z-spread are compounded at the bond's coupon frequency.
Prices are per 100 nominal and spreads are decimals (0.01 is 100 basis points).
Curve time runs from the settlement date.
"""

from collections.abc import Collection
from dataclasses import dataclass
from datetime import date

import numpy as np
from numpy.typing import NDArray
from scipy.optimize import brentq

from quant_finance.pricing.bond import (
    BASIS_POINT,
    FixedRateBond,
    accrued_interest,
    cash_flow_times,
    yield_from_price,
)
from quant_finance.rates.curve import ZeroCurve


@dataclass(frozen=True)
class SpreadAnalysis:
    """A bond's price measured against a government curve.

    Attributes:
        yield_: The bond's yield at its price
        government_yield: Par yield on the curve at the bond's maturity
        g_spread: Bond yield less government yield
        z_spread: Constant spread over the zero curve that gives the price
        curve_price: Clean price with no spread, per 100
        spread_dv01: Fall in price for a 1 bp rise in the Z-spread, per 100
    """

    yield_: float
    government_yield: float
    g_spread: float
    z_spread: float
    curve_price: float
    spread_dv01: float


def _payments(
    bond: FixedRateBond,
    settlement: date,
    curve: ZeroCurve,
    holidays: Collection[date] | None,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Payment times and amounts, for a bond the curve can price."""
    times, amounts = cash_flow_times(bond, settlement, holidays)
    maturity = float(times[-1])
    if maturity < curve.start:
        raise ValueError(
            f"the bond matures in {maturity:.2f} years, before the curve starts "
            f"at {curve.start:.2f}"
        )
    if maturity > curve.end:
        raise ValueError(
            f"the bond matures in {maturity:.1f} years, beyond the curve's "
            f"{curve.end:g}"
        )
    return times, amounts


def _present_value(
    times: NDArray[np.float64],
    amounts: NDArray[np.float64],
    zero_rates: NDArray[np.float64],
    spread: float,
    frequency: int,
) -> float:
    growth = 1.0 + (zero_rates + spread) / frequency
    if np.any(growth <= 0):
        raise ValueError("the spread is too negative to discount with")
    return float(np.sum(amounts * growth ** (-frequency * times)))


def curve_price(
    bond: FixedRateBond,
    settlement: date,
    curve: ZeroCurve,
    z_spread: float = 0.0,
    holidays: Collection[date] | None = None,
) -> float:
    """Clean price from discounting each payment on the curve plus a spread.

    Raises:
        ValueError: If the settlement date is invalid for the bond, the curve
            does not reach its maturity, or the spread is too negative
    """
    times, amounts = _payments(bond, settlement, curve, holidays)
    rates = curve.zero_rate(times, bond.frequency)
    dirty = _present_value(times, amounts, rates, z_spread, bond.frequency)
    return dirty - accrued_interest(bond, settlement, holidays)


def z_spread(
    bond: FixedRateBond,
    settlement: date,
    curve: ZeroCurve,
    clean_price: float,
    holidays: Collection[date] | None = None,
) -> float:
    """The constant spread over the zero curve that gives the clean price.

    Returns NaN when no spread gives that price, for example when the dirty
    price is not positive.

    Raises:
        ValueError: If the settlement date is invalid for the bond or the curve
            does not reach its maturity
    """
    times, amounts = _payments(bond, settlement, curve, holidays)
    rates = curve.zero_rate(times, bond.frequency)
    target = clean_price + accrued_interest(bond, settlement, holidays)

    def error(spread: float) -> float:
        return _present_value(times, amounts, rates, spread, bond.frequency) - target

    low, high = -0.9, 1.0
    while error(high) > 0 and high < 1e6:
        high *= 10
    if not error(low) >= 0 >= error(high):
        return float("nan")
    return float(brentq(error, low, high, xtol=1e-14, maxiter=200))


def analyse_spreads(
    bond: FixedRateBond,
    settlement: date,
    curve: ZeroCurve,
    clean_price: float,
    holidays: Collection[date] | None = None,
) -> SpreadAnalysis:
    """Yield, G-spread, Z-spread and spread DV01 of a bond at a price.

    Raises:
        ValueError: As for z_spread, if no yield or spread gives the price, or
            if the bond has less than one coupon period left
    """
    times, _ = _payments(bond, settlement, curve, holidays)
    government = curve.par_yield(float(times[-1]), bond.frequency)
    yield_ = yield_from_price(bond, settlement, clean_price, holidays)
    spread = z_spread(bond, settlement, curve, clean_price, holidays)
    if np.isnan(yield_) or np.isnan(spread):
        raise ValueError("no yield and spread give that price")
    up, down = (
        curve_price(bond, settlement, curve, spread + shift, holidays)
        for shift in (BASIS_POINT, -BASIS_POINT)
    )
    return SpreadAnalysis(
        yield_=yield_,
        government_yield=government,
        g_spread=yield_ - government,
        z_spread=spread,
        curve_price=curve_price(bond, settlement, curve, 0.0, holidays),
        spread_dv01=(down - up) / 2,
    )
