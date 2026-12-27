"""Cross-checks of the zero curve and Z-spread against QuantLib."""

from datetime import date

import pytest
import QuantLib as ql

from quant_finance.pricing.bond import FixedRateBond
from quant_finance.pricing.spread import curve_price, z_spread
from quant_finance.rates.curve import ZeroCurve, bootstrap_par_curve
from tests.test_bond_quantlib import ql_bond, ql_date
from tests.test_curve import boe_curve

SETTLEMENT = date(2026, 12, 7)


def test_bootstrap_matches_quantlib():
    """Semi-annual par bonds, log-linear discount factors."""
    par = {0.5: 0.046, 1: 0.0473, 1.5: 0.0478, 2: 0.0481, 2.5: 0.048, 3: 0.0481}
    today = ql_date(SETTLEMENT)
    ql.Settings.instance().evaluationDate = today
    day_count = ql.Thirty360(ql.Thirty360.BondBasis)
    helpers = [
        ql.FixedRateBondHelper(
            ql.QuoteHandle(ql.SimpleQuote(100.0)),
            0,
            100.0,
            ql.Schedule(
                today,
                today + ql.Period(round(12 * t), ql.Months),
                ql.Period(ql.Semiannual),
                ql.NullCalendar(),
                ql.Unadjusted,
                ql.Unadjusted,
                ql.DateGeneration.Backward,
                False,
            ),
            [rate],
            day_count,
        )
        for t, rate in par.items()
    ]
    theirs = ql.PiecewiseLogLinearDiscount(today, helpers, day_count)
    ours = bootstrap_par_curve(par)
    for t in (0.5, 1.0, 1.75, 2.0, 3.0):
        assert float(ours.discount_factor(t)) == pytest.approx(
            theirs.discount(t), abs=1e-10
        )


@pytest.mark.parametrize("price", [85.0, 100.0, 112.0])
@pytest.mark.parametrize("years", [2, 5, 10])
def test_z_spread_matches_quantlib(price, years):
    """QuantLib given the same curve on the coupon dates."""
    bond = FixedRateBond.gilt(0.055, date(SETTLEMENT.year + years, 12, 7))
    curve = boe_curve()
    theirs, day_count = ql_bond(bond)
    today = ql_date(SETTLEMENT)
    ql.Settings.instance().evaluationDate = today
    dates = [today] + [today + ql.Period(6 * k, ql.Months) for k in range(1, 61)]
    factors = [float(curve.discount_factor(k / 2)) for k in range(61)]
    discount = ql.DiscountCurve(dates, factors, ql.Thirty360(ql.Thirty360.BondBasis))

    spread = ql.BondFunctions.zSpread(
        theirs,
        ql.BondPrice(price, ql.BondPrice.Clean),
        discount,
        ql.Thirty360(ql.Thirty360.BondBasis),
        ql.Compounded,
        ql.Semiannual,
        today,
        1e-12,
        200,
    )
    assert z_spread(bond, SETTLEMENT, curve, price) == pytest.approx(spread, abs=1e-9)
    assert curve_price(bond, SETTLEMENT, curve, spread) == pytest.approx(price)


def test_flat_curve_discount_factor():
    curve = ZeroCurve.from_zero_rates([1.0, 10.0], [0.05, 0.05], frequency=2)
    theirs = ql.InterestRate(
        0.05, ql.Thirty360(ql.Thirty360.BondBasis), ql.Compounded, ql.Semiannual
    )
    assert float(curve.discount_factor(3.3)) == pytest.approx(
        theirs.discountFactor(3.3)
    )
