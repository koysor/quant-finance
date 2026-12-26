"""Cross-checks of the bond module against QuantLib, an independent library.

QuantLib is a development dependency only: the module under test does not use it.
The two libraries describe the conventions differently, so the set-up here is
part of what is being checked:

- QuantLib has no US street setting. It is compounded discounting until only the
  final payment remains, and then ``SimpleThenCompounded``.
- ``SimpleThenCompounded`` alone is the US Treasury auction method.
- QuantLib treats a bond as ex-dividend from the start of its ex-coupon date,
  whereas a buyer settling on the DMO's ex-dividend date still receives the
  coupon. An ex-coupon period one business day shorter reproduces the DMO rule.
"""

import calendar
from datetime import date, timedelta

import pytest
import QuantLib as ql
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from quant_finance.pricing.bond import (
    BASIS_POINT,
    GILT_EX_DIVIDEND_DAYS,
    Convention,
    FixedRateBond,
    accrued_interest,
    bond_risk,
    business_days_before,
    dirty_price,
    england_bank_holidays,
    next_business_day,
    yield_from_price,
)

PROPERTY = settings(max_examples=200, deadline=None)

UK = ql.UnitedKingdom(ql.UnitedKingdom.Settlement)


def ql_date(d: date) -> ql.Date:
    return ql.Date(d.day, d.month, d.year)


def ql_bond(bond: FixedRateBond) -> tuple[ql.FixedRateBond, ql.DayCounter]:
    """The same bond in QuantLib, with its actual/actual day counter."""
    maturity = bond.maturity
    month_end = maturity.day == calendar.monthrange(maturity.year, maturity.month)[1]
    # Without an issue date, start far enough back to cover any settlement date
    issue = bond.issue_date or date(maturity.year - 45, maturity.month, 1)
    schedule = ql.Schedule(
        ql_date(issue),
        ql_date(maturity),
        ql.Period(12 // bond.frequency, ql.Months),
        ql.NullCalendar(),
        ql.Unadjusted,
        ql.Unadjusted,
        ql.DateGeneration.Backward,
        month_end,
        ql_date(bond.first_coupon) if bond.first_coupon else ql.Date(),
    )
    day_count = ql.ActualActual(ql.ActualActual.ISMA, schedule)
    ex_coupon = ()
    if bond.ex_dividend_days:
        period = ql.Period(bond.ex_dividend_days - 1, ql.Days)
        ex_coupon = (period, UK, ql.Unadjusted, False)
    theirs = ql.FixedRateBond(
        0,
        100.0,
        schedule,
        [bond.coupon],
        day_count,
        ql.Unadjusted,
        100.0,
        ql_date(issue),
        ql.NullCalendar(),
        *ex_coupon,
    )
    return theirs, day_count


def ql_compounding(bond: FixedRateBond, settlement: date) -> int:
    final_period = sum(
        flow.date() > ql_date(settlement) for flow in ql_bond(bond)[0].cashflows()
    )
    # The last coupon and the principal are two flows on the maturity date
    simple = bond.convention == "treasury" or (
        bond.convention == "street" and final_period == 2
    )
    return ql.SimpleThenCompounded if simple else ql.Compounded


def assert_same(bond: FixedRateBond, settlement: date, y: float) -> None:
    """Prices, accrued interest, yield and risk measures all agree."""
    theirs, day_count = ql_bond(bond)
    when = ql_date(settlement)
    ql.Settings.instance().evaluationDate = when
    compounding = ql_compounding(bond, settlement)
    frequency = bond.frequency  # QuantLib's Frequency is the count per year
    rate = ql.InterestRate(y, day_count, compounding, frequency)
    ours = bond_risk(bond, settlement, y)

    assert ours.accrued_interest == pytest.approx(theirs.accruedAmount(when), abs=1e-10)
    assert ours.dirty_price == pytest.approx(
        theirs.dirtyPrice(y, day_count, compounding, frequency, when), abs=1e-9
    )
    for measure, duration_type in (
        (ours.modified_duration, ql.Duration.Modified),
        (ours.macaulay_duration, ql.Duration.Macaulay),
    ):
        # QuantLib's durations assume compounding in the part period
        if compounding == ql.Compounded:
            assert measure == pytest.approx(
                ql.BondFunctions.duration(theirs, rate, duration_type, when)
            )
    if compounding == ql.Compounded:
        assert ours.convexity == pytest.approx(
            ql.BondFunctions.convexity(theirs, rate, when)
        )
        # QuantLib's basis point value is the change in price for a one basis
        # point rise, to second order: negative, and including convexity
        second_order = 0.5 * ours.convexity * ours.dirty_price * BASIS_POINT**2
        assert ql.BondFunctions.basisPointValue(theirs, rate, when) == pytest.approx(
            second_order - ours.dv01
        )

    price = ql.BondPrice(ours.clean_price, ql.BondPrice.Clean)
    their_yield = theirs.bondYield(
        price, day_count, compounding, frequency, when, 1e-12, 200
    )
    assert yield_from_price(bond, settlement, ours.clean_price) == pytest.approx(
        their_yield, abs=1e-8
    )


@st.composite
def trades(draw: st.DrawFn) -> tuple[FixedRateBond, date]:
    """A bond and a business day on which it settles."""
    settlement = next_business_day(draw(st.dates(date(2000, 1, 1), date(2039, 1, 1))))
    maturity = settlement + timedelta(days=draw(st.integers(10, 30 * 365)))
    coupon = draw(st.floats(0.0, 0.12))
    convention: Convention = draw(st.sampled_from(["gilt", "street", "treasury"]))
    if convention == "gilt":
        return FixedRateBond.gilt(coupon, maturity), settlement
    frequency = draw(st.sampled_from([1, 2, 4, 12]))
    return FixedRateBond(coupon, maturity, frequency, convention), settlement


@PROPERTY
@given(trades(), st.floats(-0.02, 0.15))
def test_matches_quantlib(trade: tuple[FixedRateBond, date], y: float) -> None:
    bond, settlement = trade
    # A bond that has gone ex-dividend for its final payment has no value left
    assume(float(dirty_price(bond, settlement, y)) > 1.0)
    assert_same(bond, settlement, y)


@pytest.mark.parametrize("convention", ["gilt", "street", "treasury"])
def test_final_coupon_period(convention: Convention) -> None:
    bond = FixedRateBond(0.04, date(2036, 12, 7), convention=convention)
    assert_same(bond, date(2036, 9, 8), 0.05)


@pytest.mark.parametrize("days_from_ex_date", [-1, 0, 1])
def test_ex_dividend_boundary(days_from_ex_date: int) -> None:
    bond = FixedRateBond.gilt(0.04, date(2036, 12, 7))
    ex_date = business_days_before(date(2026, 12, 7), GILT_EX_DIVIDEND_DAYS)
    settlement = ex_date + timedelta(days=days_from_ex_date)

    assert_same(bond, settlement, 0.05)
    assert (accrued_interest(bond, settlement) < 0) == (days_from_ex_date > 0)


@pytest.mark.parametrize(
    "first_coupon",
    [date(2025, 3, 7), date(2025, 9, 7)],
    ids=["short", "long"],
)
@pytest.mark.parametrize(
    "settlement", [date(2025, 1, 15), date(2025, 2, 27), date(2025, 9, 15)]
)
def test_irregular_first_coupon(first_coupon: date, settlement: date) -> None:
    bond = FixedRateBond.gilt(0.045, date(2035, 3, 7), date(2025, 1, 15), first_coupon)
    assert_same(bond, settlement, 0.047)


# QuantLib lacks the one-off holiday moves of 1995, so start the year after
@pytest.mark.parametrize("year", range(1996, 2041))
def test_bank_holidays(year: int) -> None:
    day = date(year, 1, 1)
    closed = set()
    while day.year == year:
        if day.weekday() < 5 and UK.isHoliday(ql_date(day)):
            closed.add(day)
        day += timedelta(days=1)
    assert closed == {d for d in england_bank_holidays(year) if d.weekday() < 5}
