"""G-spread, Z-spread and spread DV01."""

from datetime import date

import pytest

from quant_finance.pricing.bond import (
    FixedRateBond,
    cash_flow_times,
    cash_flows,
    clean_price,
)
from quant_finance.pricing.spread import analyse_spreads, curve_price, z_spread
from quant_finance.rates.curve import ZeroCurve
from tests.test_curve import boe_curve

SETTLEMENT = date(2026, 12, 7)
BOND = FixedRateBond.gilt(0.055, date(2031, 12, 7))


def test_cash_flow_times_are_in_years():
    times, amounts = cash_flow_times(BOND, SETTLEMENT)
    assert times == pytest.approx([k / 2 for k in range(1, 11)])
    assert list(amounts) == [a for _, a in cash_flows(BOND, SETTLEMENT)]


def test_worked_example():
    """Two payments, discounted one at a time."""
    curve = ZeroCurve.from_zero_rates([0.5, 1.0], [0.04, 0.05], frequency=2)
    bond = FixedRateBond(0.06, date(2027, 12, 7))
    spread = 0.01
    expected = 3 / (1 + 0.05 / 2) + 103 / (1 + 0.06 / 2) ** 2
    assert curve_price(bond, SETTLEMENT, curve, spread) == pytest.approx(expected)
    assert z_spread(bond, SETTLEMENT, curve, expected) == pytest.approx(spread)


def test_analysis_on_the_bank_of_england_curve():
    curve = boe_curve()
    result = analyse_spreads(BOND, SETTLEMENT, curve, 100.0)
    assert result.yield_ == pytest.approx(0.055)
    assert result.government_yield == curve.par_yield(5.0)
    assert result.g_spread == pytest.approx(0.055 - curve.par_yield(5.0))
    # On a gently sloping curve the two spreads are close
    assert result.z_spread == pytest.approx(result.g_spread, abs=5e-4)
    assert result.curve_price > 100.0
    assert curve_price(BOND, SETTLEMENT, curve, result.z_spread) == pytest.approx(100)
    # Five years at about 5% is a modified duration a little over 4
    assert 0.042 < result.spread_dv01 < 0.046


def test_ex_dividend_settlement():
    curve = boe_curve()
    settlement = date(2026, 12, 2)
    bond = FixedRateBond.gilt(0.055, date(2031, 12, 7))
    price = curve_price(bond, settlement, curve, 0.01)
    assert z_spread(bond, settlement, curve, price) == pytest.approx(0.01)


@pytest.mark.parametrize(
    ("maturity", "message"),
    [(date(2027, 3, 7), "before the curve starts"), (date(2080, 12, 7), "beyond")],
)
def test_bond_outside_the_curve(maturity, message):
    with pytest.raises(ValueError, match=message):
        analyse_spreads(FixedRateBond.gilt(0.05, maturity), SETTLEMENT, boe_curve(), 99)


def test_price_no_spread_can_give():
    curve = boe_curve()
    assert z_spread(BOND, SETTLEMENT, curve, 0.0) != z_spread(
        BOND, SETTLEMENT, curve, 0.0
    )
    with pytest.raises(ValueError, match="no yield and spread"):
        analyse_spreads(BOND, SETTLEMENT, curve, 0.0)


def test_spread_too_negative():
    with pytest.raises(ValueError, match="too negative"):
        curve_price(BOND, SETTLEMENT, boe_curve(), -3.0)


def test_negative_spread_for_a_rich_bond():
    curve = boe_curve()
    rich = float(clean_price(BOND, SETTLEMENT, 0.03))
    result = analyse_spreads(BOND, SETTLEMENT, curve, rich)
    assert result.g_spread < 0
    assert result.z_spread < 0
