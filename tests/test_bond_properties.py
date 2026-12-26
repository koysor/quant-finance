"""Relationships that hold for every fixed-rate bond, and numerical checks."""

from datetime import date, timedelta

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from quant_finance.pricing.bond import (
    BASIS_POINT,
    FixedRateBond,
    accrued_interest,
    bond_risk,
    clean_price,
    dirty_price,
    yield_from_price,
)

PROPERTY = settings(max_examples=200, deadline=None)

coupons = st.floats(0.0, 0.12)
yields = st.floats(-0.02, 0.15)
frequencies = st.sampled_from([1, 2, 4])
conventions = st.sampled_from(["gilt", "street", "treasury"])


@st.composite
def trades(draw):
    """A bond and a settlement date within its life."""
    settlement = draw(st.dates(date(2000, 1, 1), date(2060, 1, 1)))
    days = draw(st.integers(2, 40 * 365))
    bond = FixedRateBond(
        coupon=draw(coupons),
        maturity=settlement + timedelta(days=days),
        frequency=draw(frequencies),
        convention=draw(conventions),
        ex_dividend_days=draw(st.sampled_from([0, 7])),
    )
    return bond, settlement


@PROPERTY
@given(trades(), yields)
def test_yield_recovers_from_price(trade, y):
    bond, settlement = trade
    price = float(clean_price(bond, settlement, y))
    recovered = yield_from_price(bond, settlement, price)
    # A bond days from maturity barely depends on its yield, so compare prices
    assert clean_price(bond, settlement, recovered) == pytest.approx(price, abs=1e-8)


@PROPERTY
@given(trades(), yields)
def test_price_falls_and_is_convex_in_yield(trade, y):
    risk = bond_risk(*trade, y)
    assert risk.dv01 > 0
    assert risk.convexity > 0
    assert dirty_price(*trade, y + 0.01) < dirty_price(*trade, y)


@PROPERTY
@given(trades(), yields)
def test_dirty_is_clean_plus_accrued(trade, y):
    risk = bond_risk(*trade, y)
    assert risk.dirty_price == pytest.approx(
        risk.clean_price + accrued_interest(*trade)
    )
    assert risk.dirty_price > 0


@PROPERTY
@given(st.floats(0.0, 0.12), st.integers(1, 60), frequencies)
def test_par_on_a_coupon_date(coupon, periods, frequency):
    months = periods * 12 // frequency
    maturity = date(2030 + months // 12, 1 + months % 12, 15)
    bond = FixedRateBond(coupon, maturity, frequency)
    assert dirty_price(bond, date(2030, 1, 15), coupon) == pytest.approx(100.0)


@PROPERTY
@given(trades(), yields)
def test_macaulay_duration_is_within_the_bonds_life(trade, y):
    bond, settlement = trade
    life = (bond.maturity - settlement).days / 365
    # Coupon periods are not exactly equal in days
    assert 0 < bond_risk(bond, settlement, y).macaulay_duration <= life * 1.02 + 0.02


@pytest.mark.parametrize("convention", ["gilt", "street", "treasury"])
@pytest.mark.parametrize("settlement", [date(2027, 2, 1), date(2056, 9, 1)])
def test_sensitivities_converge_to_finite_differences(convention, settlement):
    """Central differences approach the exact derivatives at second order."""
    bond = FixedRateBond(0.045, date(2056, 12, 7), convention=convention)
    y = 0.05
    risk = bond_risk(bond, settlement, y)

    def errors(h):
        up, mid, down = dirty_price(bond, settlement, [y + h, y, y - h])
        slope = (up - down) / (2 * h)
        curve = (up - 2 * mid + down) / h**2
        return (
            abs(-slope * BASIS_POINT - risk.dv01),
            abs(curve / mid - risk.convexity),
        )

    coarse, fine = errors(4e-3), errors(2e-3)
    for wide, narrow in zip(coarse, fine):
        assert wide / narrow == pytest.approx(4.0, rel=0.02)
    assert risk.modified_duration == pytest.approx(
        risk.dv01 / BASIS_POINT / risk.dirty_price
    )
