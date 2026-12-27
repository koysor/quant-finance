"""Fixed-rate government bonds: price, yield, accrued interest and risk.

Covers conventional UK gilts and US Treasury notes and bonds: a fixed coupon,
paid one, two, four or twelve times a year, and the principal repaid at
maturity. Coupon dates are counted back from maturity and are not moved for
weekends. Accrual uses actual/actual (ICMA): actual days over the actual days
in the coupon period.

A yield is turned into a price under one of three conventions, which differ
only in how a part period is discounted:

- ``"gilt"``: compound throughout, as in the UK Debt Management Office formulae;
- ``"street"``: compound, but simple once only the final payment remains;
- ``"treasury"``: simple interest for the first part period, as used to price
  US Treasury auctions.

Prices are per 100 nominal; coupons and yields are decimals (0.05 is 5%).
Yields are compounded at the coupon frequency.

Not covered: bills, strips, index-linked and floating-rate bonds, call options,
and market holidays outside England and Wales.
"""

import calendar
from collections.abc import Collection
from dataclasses import dataclass
from datetime import date, timedelta
from functools import lru_cache
from typing import Literal, Self

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy.optimize import brentq

Convention = Literal["gilt", "street", "treasury"]

FACE = 100.0
BASIS_POINT = 1e-4
GILT_EX_DIVIDEND_DAYS = 7

# Bank holidays moved or added by proclamation, which no rule can predict
_ADDED_HOLIDAYS = {
    1995: [date(1995, 5, 8)],
    1999: [date(1999, 12, 31)],
    2002: [date(2002, 6, 3), date(2002, 6, 4)],
    2011: [date(2011, 4, 29)],
    2012: [date(2012, 6, 4), date(2012, 6, 5)],
    2020: [date(2020, 5, 8)],
    2022: [date(2022, 6, 2), date(2022, 6, 3), date(2022, 9, 19)],
    2023: [date(2023, 5, 8)],
}
_REMOVED_HOLIDAYS = {
    1995: [date(1995, 5, 1)],
    2002: [date(2002, 5, 27)],
    2012: [date(2012, 5, 28)],
    2020: [date(2020, 5, 4)],
    2022: [date(2022, 5, 30)],
}


def _easter_sunday(year: int) -> date:
    """Gregorian Easter (the anonymous algorithm)."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    el = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 19 * el) // 433
    month = (h + el - 7 * m + 90) // 25
    day = (h + el - 7 * m + 33 * month + 19) % 32
    return date(year, month, day)


def _first_monday(year: int, month: int) -> date:
    first = date(year, month, 1)
    return first + timedelta(days=(-first.weekday()) % 7)


def _last_monday(year: int, month: int) -> date:
    last = date(year, month, calendar.monthrange(year, month)[1])
    return last - timedelta(days=last.weekday())


@lru_cache
def england_bank_holidays(year: int) -> frozenset[date]:
    """Bank holidays in England and Wales, including substitute days."""
    easter = _easter_sunday(year)
    new_year = date(year, 1, 1)
    christmas = date(year, 12, 25)
    holidays = {
        new_year + timedelta(days={5: 2, 6: 1}.get(new_year.weekday(), 0)),
        easter - timedelta(days=2),
        easter + timedelta(days=1),
        _first_monday(year, 5),
        _last_monday(year, 5),
        _last_monday(year, 8),
        # Christmas and Boxing Day move past the weekend together
        christmas + timedelta(days={4: 0, 5: 2, 6: 2}.get(christmas.weekday(), 0)),
        christmas + timedelta(days={4: 3, 5: 3}.get(christmas.weekday(), 1)),
    }
    holidays.update(_ADDED_HOLIDAYS.get(year, []))
    holidays.difference_update(_REMOVED_HOLIDAYS.get(year, []))
    return frozenset(holidays)


def business_days_before(
    day: date, count: int, holidays: Collection[date] | None = None
) -> date:
    """The date ``count`` business days before ``day``.

    Args:
        day: Date to count back from
        count: Number of business days, not negative
        holidays: Non-working weekdays (default: England and Wales bank holidays)
    """
    while count > 0:
        day -= timedelta(days=1)
        closed = holidays if holidays is not None else england_bank_holidays(day.year)
        if day.weekday() < 5 and day not in closed:
            count -= 1
    return day


def next_business_day(day: date, holidays: Collection[date] | None = None) -> date:
    """The first business day after ``day``.

    Args:
        day: Date to count forward from
        holidays: Non-working weekdays (default: England and Wales bank holidays)
    """
    while True:
        day += timedelta(days=1)
        closed = holidays if holidays is not None else england_bank_holidays(day.year)
        if day.weekday() < 5 and day not in closed:
            return day


def price_in_32nds(price: float) -> str:
    """A price as US Treasuries are quoted: points and thirty-seconds.

    ``"99-16"`` is 99 and 16/32, or 99.5, and a trailing ``+`` adds half a
    thirty-second. The price is rounded to the nearest 1/64.

    Raises:
        ValueError: If price is negative or not a number
    """
    if not price >= 0:
        raise ValueError("price must not be negative")
    points, sixty_fourths = divmod(round(price * 64), 64)
    thirty_seconds, half = divmod(sixty_fourths, 2)
    return f"{points}-{thirty_seconds:02d}{'+' if half else ''}"


@dataclass(frozen=True)
class FixedRateBond:
    """A bond paying a fixed coupon and repaying 100 at maturity.

    Attributes:
        coupon: Annual coupon rate as a decimal
        maturity: Redemption date; coupon dates are counted back from it
        frequency: Coupons a year (1, 2, 4 or 12)
        convention: How a part period is discounted
        ex_dividend_days: Business days before a coupon date from which a
            buyer no longer receives that coupon; 0 for none
        issue_date: Start of accrual, needed only until the first coupon of a
            new issue whose first period is short or long
        first_coupon: Date of the first payment (default: the first coupon date
            after issue); give a later one for a long first coupon
    """

    coupon: float
    maturity: date
    frequency: int = 2
    convention: Convention = "street"
    ex_dividend_days: int = 0
    issue_date: date | None = None
    first_coupon: date | None = None

    def __post_init__(self) -> None:
        if not self.coupon >= 0:
            raise ValueError("coupon must not be negative")
        if self.frequency not in (1, 2, 4, 12):
            raise ValueError("frequency must be 1, 2, 4 or 12")
        if self.convention not in ("gilt", "street", "treasury"):
            raise ValueError(f"Unknown convention {self.convention!r}")
        if self.ex_dividend_days < 0:
            raise ValueError("ex_dividend_days must not be negative")
        if self.issue_date is not None and self.issue_date >= self.maturity:
            raise ValueError("issue_date must be before maturity")
        if self.first_coupon is not None:
            if self.issue_date is None or self.first_coupon <= self.issue_date:
                raise ValueError("first_coupon needs an earlier issue_date")
            if self.first_coupon not in _quasi_dates(self, self.issue_date):
                raise ValueError(
                    "first_coupon must be a coupon date no later than maturity"
                )

    @classmethod
    def gilt(
        cls,
        coupon: float,
        maturity: date,
        issue_date: date | None = None,
        first_coupon: date | None = None,
    ) -> Self:
        """A conventional UK gilt: semi-annual, with an ex-dividend period."""
        return cls(
            coupon,
            maturity,
            convention="gilt",
            ex_dividend_days=GILT_EX_DIVIDEND_DAYS,
            issue_date=issue_date,
            first_coupon=first_coupon,
        )

    @classmethod
    def treasury(
        cls,
        coupon: float,
        maturity: date,
        convention: Convention = "street",
        issue_date: date | None = None,
    ) -> Self:
        """A US Treasury note or bond: semi-annual, no ex-dividend period."""
        return cls(coupon, maturity, convention=convention, issue_date=issue_date)


@dataclass(frozen=True)
class BondRisk:
    """Price and yield sensitivities of a bond at one yield, per 100 nominal.

    Attributes:
        clean_price: Quoted price, excluding accrued interest
        accrued_interest: Negative in an ex-dividend period
        dirty_price: Amount paid: clean price plus accrued interest
        macaulay_duration: Average time to the payments, weighted by their
            present values, in years
        modified_duration: Fall in dirty price per unit rise in yield, as a
            fraction of the dirty price
        dv01: Fall in price for a one basis point rise in yield
        convexity: Second derivative of dirty price in yield, over dirty price
    """

    clean_price: float
    accrued_interest: float
    dirty_price: float
    macaulay_duration: float
    modified_duration: float
    dv01: float
    convexity: float


def _coupon_date(bond: FixedRateBond, periods_before_maturity: int) -> date:
    maturity = bond.maturity
    months = maturity.year * 12 + maturity.month - 1
    months -= periods_before_maturity * (12 // bond.frequency)
    year, month = divmod(months, 12)
    month += 1
    last_day = calendar.monthrange(year, month)[1]
    # A bond maturing at a month end pays at month ends
    if maturity.day == calendar.monthrange(maturity.year, maturity.month)[1]:
        return date(year, month, last_day)
    return date(year, month, min(maturity.day, last_day))


def _quasi_dates(bond: FixedRateBond, after: date) -> tuple[date, ...]:
    """Every coupon date after ``after``, up to and including maturity."""
    later = 0
    while _coupon_date(bond, later + 1) > after:
        later += 1
    return tuple(_coupon_date(bond, k) for k in range(later, -1, -1))


def _periods_between(bond: FixedRateBond, start: date, end: date) -> float:
    """Length of an interval in coupon periods, on an actual/actual basis."""
    total = 0.0
    k = 0
    while True:
        low, high = _coupon_date(bond, k + 1), _coupon_date(bond, k)
        overlap = (min(end, high) - max(start, low)).days
        total += max(overlap, 0) / (high - low).days
        if low <= start:
            return total
        k += 1


@dataclass(frozen=True)
class _Schedule:
    """Where a settlement date falls, and what the buyer will receive."""

    dates: tuple[date, ...]
    amounts: NDArray[np.float64]
    # Days to the next coupon date as a fraction of the coupon period
    stub: float
    # Full periods from the next coupon date to each payment in ``dates``
    periods: NDArray[np.float64]
    accrued: float


def _schedule(
    bond: FixedRateBond, settlement: date, holidays: Collection[date] | None
) -> _Schedule:
    if settlement >= bond.maturity:
        raise ValueError("settlement must be before maturity")
    if bond.issue_date is not None and settlement < bond.issue_date:
        raise ValueError("settlement must not be before the issue date")

    dates = _quasi_dates(bond, settlement)
    previous = _coupon_date(bond, len(dates))
    regular = FACE * bond.coupon / bond.frequency
    amounts = np.full(len(dates), regular)

    # ``paid`` is the index of the next date on which a coupon is really paid,
    # and ``start`` the date from which that coupon accrues
    paid, start = 0, previous
    if bond.issue_date is not None:
        first = bond.first_coupon or _quasi_dates(bond, bond.issue_date)[0]
        if settlement < first:
            paid, start = dates.index(first), bond.issue_date
            amounts[:paid] = 0.0
            amounts[paid] = regular * _periods_between(bond, start, first)

    accrued = regular * _periods_between(bond, start, settlement)
    if bond.ex_dividend_days:
        ex_date = business_days_before(dates[paid], bond.ex_dividend_days, holidays)
        if settlement > ex_date:
            accrued -= float(amounts[paid])
            amounts[paid] = 0.0
    amounts[-1] += FACE

    return _Schedule(
        dates=dates,
        amounts=amounts,
        stub=(dates[0] - settlement).days / (dates[0] - previous).days,
        periods=np.arange(len(dates), dtype=np.float64),
        accrued=accrued,
    )


def cash_flows(
    bond: FixedRateBond,
    settlement: date,
    holidays: Collection[date] | None = None,
) -> list[tuple[date, float]]:
    """Payments a buyer settling on ``settlement`` will receive, per 100.

    Every remaining coupon date is listed. The amount is zero for a coupon the
    buyer will not receive because the bond is already ex-dividend, and for a
    date passed over by a long first coupon.

    Raises:
        ValueError: If settlement is on or after maturity, or before issue
    """
    schedule = _schedule(bond, settlement, holidays)
    return [
        (d, float(a)) for d, a in zip(schedule.dates, schedule.amounts, strict=True)
    ]


def cash_flow_times(
    bond: FixedRateBond,
    settlement: date,
    holidays: Collection[date] | None = None,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Time in years to each payment in cash_flows, and its amount per 100.

    Time is counted in coupon periods on the same actual/actual basis as the
    yield formulae, then divided by the coupon frequency.

    Raises:
        ValueError: As for cash_flows
    """
    schedule = _schedule(bond, settlement, holidays)
    times = (schedule.periods + schedule.stub) / bond.frequency
    return times, schedule.amounts


def accrued_interest(
    bond: FixedRateBond,
    settlement: date,
    holidays: Collection[date] | None = None,
) -> float:
    """Interest the buyer pays the seller, per 100; negative when ex-dividend."""
    return _schedule(bond, settlement, holidays).accrued


def _discounting(
    bond: FixedRateBond, schedule: _Schedule
) -> tuple[float, NDArray[np.float64]]:
    """The simple-interest fraction ``a`` and compound exponents ``k``.

    Each discount factor is (1 + y/f)^-k * (1 + a*y/f)^-1: compound discounting
    has a = 0 and k including the part period, and simple discounting of the
    part period has a = stub.
    """
    final_period = len(schedule.dates) == 1
    simple = bond.convention == "treasury" or (
        bond.convention == "street" and final_period
    )
    if simple:
        return schedule.stub, schedule.periods
    return 0.0, schedule.periods + schedule.stub


def _discounted(
    bond: FixedRateBond, schedule: _Schedule, y: NDArray[np.float64]
) -> NDArray[np.float64]:
    """Present value of each payment, along a new last axis."""
    a, k = _discounting(bond, schedule)
    rate = y[..., np.newaxis] / bond.frequency
    if np.any(1.0 + rate <= 0) or np.any(1.0 + a * rate <= 0):
        raise ValueError("yield is too negative to discount with")
    result: NDArray[np.float64] = (
        schedule.amounts * (1.0 + rate) ** -k / (1.0 + a * rate)
    )
    return result


def _derivatives(
    bond: FixedRateBond,
    schedule: _Schedule,
    y: NDArray[np.float64],
    pv: NDArray[np.float64],
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """First and second derivatives of the dirty price in yield.

    ``pv`` is the present value of each payment at ``y``, from _discounted.
    """
    f = bond.frequency
    a, k = _discounting(bond, schedule)
    base = 1.0 + y[..., np.newaxis] / f
    part = 1.0 + a * y[..., np.newaxis] / f
    # -d ln(discount factor) / dy, then the second derivative over the factor
    slope = k / f / base + a / f / part
    curve = slope**2 + k / f**2 / base**2 + a**2 / f**2 / part**2
    return -np.sum(slope * pv, axis=-1), np.sum(curve * pv, axis=-1)


def dirty_price(
    bond: FixedRateBond,
    settlement: date,
    yield_: ArrayLike,
    holidays: Collection[date] | None = None,
) -> NDArray[np.float64]:
    """Present value per 100 of the remaining cash flows at a yield.

    Args:
        bond: The bond
        settlement: Date the trade settles
        yield_: Yield(s) as decimals, compounded at the coupon frequency
        holidays: Non-working weekdays for the ex-dividend date

    Raises:
        ValueError: If settlement is outside the bond's life, or a yield is so
            negative that a discount factor is not positive
    """
    schedule = _schedule(bond, settlement, holidays)
    pv = _discounted(bond, schedule, np.asarray(yield_, np.float64))
    result: NDArray[np.float64] = np.asarray(np.sum(pv, axis=-1))[()]
    return result


def clean_price(
    bond: FixedRateBond,
    settlement: date,
    yield_: ArrayLike,
    holidays: Collection[date] | None = None,
) -> NDArray[np.float64]:
    """Quoted price per 100 at a yield: dirty price less accrued interest."""
    accrued = accrued_interest(bond, settlement, holidays)
    result: NDArray[np.float64] = (
        dirty_price(bond, settlement, yield_, holidays) - accrued
    )
    return result


def yield_from_price(
    bond: FixedRateBond,
    settlement: date,
    price: float,
    holidays: Collection[date] | None = None,
) -> float:
    """Yield at which the bond has the given clean price.

    Returns:
        The yield as a decimal, or NaN if no yield above -90% gives the price

    Raises:
        ValueError: If settlement is outside the bond's life
    """
    schedule = _schedule(bond, settlement, holidays)
    target = price + schedule.accrued

    def error(y: float) -> float:
        return float(np.sum(_discounted(bond, schedule, np.asarray(y)))) - target

    low, high = -0.9, 1.0
    while error(high) > 0 and high < 1e6:
        high *= 10
    if not (error(low) >= 0 >= error(high)):
        return float("nan")
    return float(brentq(error, low, high, xtol=1e-14, maxiter=200))


def bond_risk(
    bond: FixedRateBond,
    settlement: date,
    yield_: float,
    holidays: Collection[date] | None = None,
) -> BondRisk:
    """Prices, duration, DV01 and convexity at a yield.

    The sensitivities are exact derivatives of the price under the bond's
    convention, taken on the dirty price.

    Raises:
        ValueError: As for dirty_price
    """
    schedule = _schedule(bond, settlement, holidays)
    y = np.asarray(yield_, np.float64)
    pv = _discounted(bond, schedule, y)
    first, second = _derivatives(bond, schedule, y, pv)
    dirty, slope = float(np.sum(pv)), float(first)
    modified = -slope / dirty
    times = (schedule.periods + schedule.stub) / bond.frequency
    return BondRisk(
        clean_price=dirty - schedule.accrued,
        accrued_interest=schedule.accrued,
        dirty_price=dirty,
        macaulay_duration=float(np.sum(times * pv)) / dirty,
        modified_duration=modified,
        dv01=-slope * BASIS_POINT,
        convexity=float(second) / dirty,
    )
