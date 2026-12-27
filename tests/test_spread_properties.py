"""Relationships that hold for every bond and curve."""

from datetime import date, timedelta

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from quant_finance.pricing.bond import FixedRateBond, clean_price
from quant_finance.pricing.spread import curve_price, z_spread
from quant_finance.rates.curve import ZeroCurve, bootstrap_par_curve

PROPERTY = settings(max_examples=200, deadline=None)

SETTLEMENT = date(2026, 12, 7)
rates = st.floats(-0.01, 0.12)
spreads = st.floats(-0.02, 0.2)


@st.composite
def bonds(draw):
    days = draw(st.integers(200, 29 * 365))
    return FixedRateBond(
        coupon=draw(st.floats(0.0, 0.12)),
        maturity=SETTLEMENT + timedelta(days=days),
        convention=draw(st.sampled_from(["gilt", "street"])),
    )


@st.composite
def curves(draw):
    times = (0.5, 1.0, 2.0, 5.0, 10.0, 30.0)
    zero_rates = draw(st.lists(rates, min_size=len(times), max_size=len(times)))
    return ZeroCurve.from_zero_rates(times, zero_rates)


@PROPERTY
@given(bonds(), rates)
def test_flat_curve_agrees_with_the_yield_formula(bond, y):
    """With one rate for every maturity, the curve price is the yield price."""
    # In the final period the street convention switches to simple interest
    if bond.convention == "street" and (bond.maturity - SETTLEMENT).days <= 200:
        return
    flat = ZeroCurve.from_zero_rates([0.5, 30.0], [y, y], frequency=2)
    assert curve_price(bond, SETTLEMENT, flat) == pytest.approx(
        float(clean_price(bond, SETTLEMENT, y)), abs=1e-9
    )


@PROPERTY
@given(bonds(), curves(), spreads)
def test_z_spread_recovers_from_price(bond, curve, spread):
    price = curve_price(bond, SETTLEMENT, curve, spread)
    recovered = z_spread(bond, SETTLEMENT, curve, price)
    assert curve_price(bond, SETTLEMENT, curve, recovered) == pytest.approx(
        price, abs=1e-8
    )


@PROPERTY
@given(bonds(), curves(), spreads)
def test_wider_spread_lowers_the_price(bond, curve, spread):
    assert curve_price(bond, SETTLEMENT, curve, spread + 1e-3) < curve_price(
        bond, SETTLEMENT, curve, spread
    )


@PROPERTY
@given(
    st.floats(0.0, 0.08),
    st.lists(st.floats(-0.005, 0.005), min_size=5, max_size=5),
)
def test_bootstrap_reprices_its_inputs(level, steps):
    # Neighbouring yields are kept close: a curve that jumps from 0% to 10%
    # has no positive discount factors to fit it
    maturities = (0.5, 1.0, 2.0, 5.0, 10.0, 30.0)
    par = [level]
    for step in steps:
        par.append(par[-1] + step)
    curve = bootstrap_par_curve(dict(zip(maturities, par)))
    for maturity, rate in zip(maturities[1:], par[1:]):
        assert curve.par_yield(maturity) == pytest.approx(rate, abs=1e-10)
