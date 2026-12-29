"""Zero-coupon (discount) curves: building them and reading rates off them.

A curve is a set of discount factors at known maturities, in years. Between
them the logarithm of the discount factor is interpolated in a straight line,
so the forward rate is constant from one maturity to the next. Before the
first maturity the zero rate is flat; beyond the last there is no
extrapolation.

Rates are decimals (0.05 is 5%). A ``frequency`` is the number of times a year
a rate is compounded; ``None`` means continuous compounding.
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Self

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy.optimize import brentq

# Allowance for rounding when a time is meant to be on the coupon grid
_TOLERANCE = 1e-9


@dataclass(frozen=True)
class ZeroCurve:
    """Discount factors at increasing maturities.

    Attributes:
        times: Maturities in years, positive and increasing
        discount_factors: Value today of 1 paid at each maturity
    """

    times: tuple[float, ...]
    discount_factors: tuple[float, ...]

    def __post_init__(self) -> None:
        if not self.times or len(self.times) != len(self.discount_factors):
            raise ValueError("a curve needs one discount factor for each maturity")
        times = np.array(self.times)
        factors = np.array(self.discount_factors)
        if not (np.all(np.isfinite(times)) and times[0] > 0):
            raise ValueError("maturities must be positive")
        if not np.all(np.diff(times) > 0):
            raise ValueError("maturities must be increasing")
        if not (np.all(np.isfinite(factors)) and np.all(factors > 0)):
            raise ValueError("discount factors must be positive")

    @classmethod
    def from_zero_rates(
        cls,
        times: Sequence[float],
        rates: Sequence[float],
        frequency: int | None = None,
    ) -> Self:
        """A curve from zero rates, by default continuously compounded."""
        t = np.asarray(times, np.float64)
        r = np.asarray(rates, np.float64)
        if frequency is None:
            factors = np.exp(-r * t)
        else:
            factors = (1.0 + r / frequency) ** (-frequency * t)
        return cls(tuple(t.tolist()), tuple(factors.tolist()))

    @property
    def start(self) -> float:
        """The first maturity on the curve."""
        return self.times[0]

    @property
    def end(self) -> float:
        """The last maturity on the curve."""
        return self.times[-1]

    def discount_factor(self, t: ArrayLike) -> NDArray[np.float64]:
        """Value today of 1 paid after ``t`` years.

        Raises:
            ValueError: If a time is negative or beyond the end of the curve
        """
        times = np.asarray(t, np.float64)
        if np.any(times < 0) or np.any(times > self.end + _TOLERANCE):
            raise ValueError(f"the curve covers 0 to {self.end:g} years")
        logs = np.interp(
            times, (0.0, *self.times), (0.0, *np.log(self.discount_factors))
        )
        result: NDArray[np.float64] = np.exp(logs)
        return result

    def zero_rate(self, t: ArrayLike, frequency: int | None = 2) -> NDArray[np.float64]:
        """The single rate that discounts a payment after ``t`` years.

        Raises:
            ValueError: If a time is not positive or is beyond the curve
        """
        times = np.asarray(t, np.float64)
        if np.any(times <= 0):
            raise ValueError("a zero rate needs a positive time")
        factors = self.discount_factor(times)
        result: NDArray[np.float64]
        if frequency is None:
            result = -np.log(factors) / times
        else:
            result = frequency * (factors ** (-1.0 / (frequency * times)) - 1.0)
        return result

    def forward_rate(
        self, start: float, end: float, frequency: int | None = 2
    ) -> float:
        """The rate agreed today for borrowing from ``start`` to ``end``."""
        if not end > start:
            raise ValueError("end must be after start")
        growth = float(self.discount_factor(start) / self.discount_factor(end))
        if frequency is None:
            return math.log(growth) / (end - start)
        return frequency * math.expm1(math.log(growth) / (frequency * (end - start)))

    def par_yield(self, maturity: float, frequency: int = 2) -> float:
        """The coupon rate at which a new bond of this maturity prices at 100.

        A maturity between coupon dates is interpolated in a straight line
        from the par yields either side.

        Raises:
            ValueError: If the maturity is shorter than one coupon period or
                beyond the curve
        """
        periods = maturity * frequency
        if periods < 1 - _TOLERANCE:
            raise ValueError("maturity must be at least one coupon period")
        low = math.floor(periods + _TOLERANCE)
        high = math.ceil(periods - _TOLERANCE)

        def on_coupon_date(n: int) -> float:
            factors = self.discount_factor(np.arange(1, n + 1) / frequency)
            return float(frequency * (1.0 - factors[-1]) / np.sum(factors))

        if low == high:
            return on_coupon_date(low)
        weight = periods - low
        return (1 - weight) * on_coupon_date(low) + weight * on_coupon_date(high)


def bootstrap_par_curve(
    par_yields: Mapping[float, float], frequency: int = 2
) -> ZeroCurve:
    """The zero curve on which every par bond prices at exactly 100.

    Maturities are solved one at a time, shortest first. Up to one coupon
    period, the yield is a simple interest rate on a single payment, as the
    US Treasury quotes bills: D(T) = 1 / (1 + yield * T). Each longer maturity is a
    bond paying ``yield / frequency`` each period, and its discount factor is
    the one that prices the bond at par, with coupons after the previous
    maturity discounted on the interpolated curve.

    Args:
        par_yields: Par yield (a decimal) by maturity in years. Maturities
            longer than one coupon period must be whole numbers of periods
        frequency: Coupons a year

    Returns:
        A curve with one point for each maturity given

    Raises:
        ValueError: If there are no yields, a maturity does not fall on a
            coupon date, or no positive discount factor fits
    """
    if not par_yields:
        raise ValueError("at least one par yield is needed")
    times: list[float] = []
    logs: list[float] = []
    for maturity, rate in sorted(par_yields.items()):
        periods = maturity * frequency
        if periods <= 1 + _TOLERANCE:
            # A single payment, quoted as simple interest rather than compounded
            log_factor = -math.log1p(rate * maturity)
        else:
            count = round(periods)
            if abs(periods - count) > _TOLERANCE:
                raise ValueError(f"{maturity:g} years is not a whole coupon period")
            coupon_times = np.arange(1, count + 1) / frequency
            log_factor = _solve_par_bond(
                coupon_times, rate / frequency, times, logs, maturity
            )
        times.append(float(maturity))
        logs.append(log_factor)
    return ZeroCurve(tuple(times), tuple(math.exp(x) for x in logs))


def _solve_par_bond(
    coupon_times: NDArray[np.float64],
    coupon: float,
    times: list[float],
    logs: list[float],
    maturity: float,
) -> float:
    """Log discount factor at ``maturity`` that prices a par bond at 1."""
    nodes = (0.0, *times, maturity)

    def error(x: float) -> float:
        factors = np.exp(np.interp(coupon_times, nodes, (0.0, *logs, x)))
        return float(coupon * np.sum(factors) + factors[-1] - 1.0)

    low, high = -30.0, 5.0
    if not error(low) <= 0 <= error(high):
        raise ValueError(f"no discount factor fits the {maturity:g}-year par yield")
    return float(brentq(error, low, high, xtol=1e-15, maxiter=200))
