"""Unit tests for option payoff calculations."""

import numpy as np
import pytest

from quant_finance.options.payoffs import (
    OptionLeg,
    call_break_even,
    diagonal_spread_max_loss,
    long_call_payoff,
    long_put_payoff,
    put_break_even,
    short_call_payoff,
    short_put_payoff,
    strategy_payoff,
    strategy_risk,
    time_butterfly_payoff,
)
from quant_finance.pricing.black_scholes import black_scholes_call


class TestLongCallPayoff:
    """Tests for long call option payoff."""

    def test_in_the_money(self):
        """Long call ITM: stock > strike, profit = stock - strike - premium."""
        result = long_call_payoff(stock_price=110, strike=100, premium=5)
        assert result == 5.0  # 110 - 100 - 5

    def test_at_the_money(self):
        """Long call ATM: stock == strike, loss = premium."""
        result = long_call_payoff(stock_price=100, strike=100, premium=5)
        assert result == -5.0  # max(0, 0) - 5

    def test_out_of_the_money(self):
        """Long call OTM: stock < strike, loss = premium."""
        result = long_call_payoff(stock_price=90, strike=100, premium=5)
        assert result == -5.0  # max(0, -10) - 5

    def test_deep_in_the_money(self):
        """Long call deep ITM: large profit."""
        result = long_call_payoff(stock_price=200, strike=100, premium=10)
        assert result == 90.0  # 200 - 100 - 10

    def test_array_input(self):
        """Long call with array of stock prices."""
        stock_prices = np.array([80, 90, 100, 110, 120])
        result = long_call_payoff(stock_price=stock_prices, strike=100, premium=5)
        expected = np.array([-5, -5, -5, 5, 15])
        np.testing.assert_array_equal(result, expected)


class TestShortCallPayoff:
    """Tests for short call option payoff."""

    def test_in_the_money(self):
        """Short call ITM: stock > strike, loss = stock - strike - premium."""
        result = short_call_payoff(stock_price=110, strike=100, premium=5)
        assert result == -5.0  # 5 - (110 - 100)

    def test_at_the_money(self):
        """Short call ATM: stock == strike, profit = premium."""
        result = short_call_payoff(stock_price=100, strike=100, premium=5)
        assert result == 5.0  # 5 - max(0, 0)

    def test_out_of_the_money(self):
        """Short call OTM: stock < strike, profit = premium."""
        result = short_call_payoff(stock_price=90, strike=100, premium=5)
        assert result == 5.0  # 5 - max(0, -10)

    def test_array_input(self):
        """Short call with array of stock prices."""
        stock_prices = np.array([80, 90, 100, 110, 120])
        result = short_call_payoff(stock_price=stock_prices, strike=100, premium=5)
        expected = np.array([5, 5, 5, -5, -15])
        np.testing.assert_array_equal(result, expected)


class TestLongPutPayoff:
    """Tests for long put option payoff."""

    def test_in_the_money(self):
        """Long put ITM: stock < strike, profit = strike - stock - premium."""
        result = long_put_payoff(stock_price=90, strike=100, premium=5)
        assert result == 5.0  # 100 - 90 - 5

    def test_at_the_money(self):
        """Long put ATM: stock == strike, loss = premium."""
        result = long_put_payoff(stock_price=100, strike=100, premium=5)
        assert result == -5.0  # max(0, 0) - 5

    def test_out_of_the_money(self):
        """Long put OTM: stock > strike, loss = premium."""
        result = long_put_payoff(stock_price=110, strike=100, premium=5)
        assert result == -5.0  # max(0, -10) - 5

    def test_deep_in_the_money(self):
        """Long put deep ITM: stock goes to zero, max profit."""
        result = long_put_payoff(stock_price=0, strike=100, premium=10)
        assert result == 90.0  # 100 - 0 - 10

    def test_array_input(self):
        """Long put with array of stock prices."""
        stock_prices = np.array([80, 90, 100, 110, 120])
        result = long_put_payoff(stock_price=stock_prices, strike=100, premium=5)
        expected = np.array([15, 5, -5, -5, -5])
        np.testing.assert_array_equal(result, expected)


class TestShortPutPayoff:
    """Tests for short put option payoff."""

    def test_in_the_money(self):
        """Short put ITM: stock < strike, loss = strike - stock - premium."""
        result = short_put_payoff(stock_price=90, strike=100, premium=5)
        assert result == -5.0  # 5 - (100 - 90)

    def test_at_the_money(self):
        """Short put ATM: stock == strike, profit = premium."""
        result = short_put_payoff(stock_price=100, strike=100, premium=5)
        assert result == 5.0  # 5 - max(0, 0)

    def test_out_of_the_money(self):
        """Short put OTM: stock > strike, profit = premium."""
        result = short_put_payoff(stock_price=110, strike=100, premium=5)
        assert result == 5.0  # 5 - max(0, -10)

    def test_array_input(self):
        """Short put with array of stock prices."""
        stock_prices = np.array([80, 90, 100, 110, 120])
        result = short_put_payoff(stock_price=stock_prices, strike=100, premium=5)
        expected = np.array([-15, -5, 5, 5, 5])
        np.testing.assert_array_equal(result, expected)


class TestBreakEven:
    """Tests for break-even calculations."""

    def test_call_break_even(self):
        """Call break-even = strike + premium."""
        assert call_break_even(strike=100, premium=5) == 105

    def test_put_break_even(self):
        """Put break-even = strike - premium."""
        assert put_break_even(strike=100, premium=5) == 95

    def test_long_call_payoff_at_break_even(self):
        """Long call payoff at break-even should be zero."""
        be = call_break_even(strike=100, premium=5)
        result = long_call_payoff(stock_price=be, strike=100, premium=5)
        assert result == 0.0

    def test_long_put_payoff_at_break_even(self):
        """Long put payoff at break-even should be zero."""
        be = put_break_even(strike=100, premium=5)
        result = long_put_payoff(stock_price=be, strike=100, premium=5)
        assert result == 0.0


class TestPayoffSymmetry:
    """Tests verifying long/short payoff symmetry."""

    def test_call_symmetry(self):
        """Long call + short call = 0 (opposite positions)."""
        stock_prices = np.array([80, 90, 100, 110, 120])
        long = long_call_payoff(stock_price=stock_prices, strike=100, premium=5)
        short = short_call_payoff(stock_price=stock_prices, strike=100, premium=5)
        np.testing.assert_array_equal(long + short, np.zeros(5))

    def test_put_symmetry(self):
        """Long put + short put = 0 (opposite positions)."""
        stock_prices = np.array([80, 90, 100, 110, 120])
        long = long_put_payoff(stock_price=stock_prices, strike=100, premium=5)
        short = short_put_payoff(stock_price=stock_prices, strike=100, premium=5)
        np.testing.assert_array_equal(long + short, np.zeros(5))


class TestStrategyPayoff:
    """Tests for multi-leg strategy payoffs."""

    PRICES = np.linspace(50.0, 150.0, 201)

    def test_single_legs_match_the_individual_payoffs(self):
        long_call = strategy_payoff(self.PRICES, [OptionLeg("call", 100)], 5.0)
        short_put = strategy_payoff(self.PRICES, [OptionLeg("put", 100, -1)], -5.0)
        np.testing.assert_array_equal(
            long_call, long_call_payoff(self.PRICES, 100, 5.0)
        )
        np.testing.assert_array_equal(
            short_put, short_put_payoff(self.PRICES, 100, 5.0)
        )

    def test_straddle_equals_the_sum_of_its_legs(self):
        legs = [OptionLeg("call", 100), OptionLeg("put", 100)]
        np.testing.assert_allclose(
            strategy_payoff(self.PRICES, legs, 10.0),
            long_call_payoff(self.PRICES, 100, 5.0)
            + long_put_payoff(self.PRICES, 100, 5.0),
        )

    def test_straddle_break_evens_give_zero_profit(self):
        legs = [OptionLeg("call", 100), OptionLeg("put", 100)]
        np.testing.assert_allclose(strategy_payoff([90.0, 110.0], legs, 10.0), 0.0)

    def test_butterfly_peaks_at_the_middle_strike(self):
        legs = [
            OptionLeg("call", 90),
            OptionLeg("call", 100, -2),
            OptionLeg("call", 110),
        ]
        payoff = strategy_payoff(self.PRICES, legs, 2.0)
        assert self.PRICES[np.argmax(payoff)] == 100.0
        assert payoff.max() == 8.0
        assert payoff.min() == -2.0

    def test_condor_is_flat_between_the_short_strikes(self):
        legs = [
            OptionLeg("call", 80),
            OptionLeg("call", 90, -1),
            OptionLeg("call", 110, -1),
            OptionLeg("call", 120),
        ]
        np.testing.assert_allclose(strategy_payoff([90.0, 100.0, 110.0], legs), 10.0)

    def test_net_credit_adds_to_the_payoff(self):
        legs = [OptionLeg("call", 100, 1), OptionLeg("call", 110, -2)]
        assert strategy_payoff(100.0, legs, net_premium=-3.0) == 3.0

    def test_accepts_a_scalar_price(self):
        assert np.ndim(strategy_payoff(100.0, [OptionLeg("call", 90)])) == 0

    def test_does_not_modify_the_input_prices(self):
        prices = self.PRICES.copy()
        strategy_payoff(prices, [OptionLeg("call", 100)], 1.0)
        np.testing.assert_array_equal(prices, self.PRICES)


def butterfly(k1, k2, k3):
    return [OptionLeg("call", k1), OptionLeg("call", k2, -2), OptionLeg("call", k3)]


class TestStrategyRisk:
    """Extremes of strategies whose options share one expiry."""

    def test_equally_spaced_butterfly(self):
        risk = strategy_risk(butterfly(90, 100, 110), net_premium=2)
        assert risk.max_profit == pytest.approx(8)
        assert risk.max_loss == pytest.approx(2)
        assert risk.break_evens == pytest.approx((92, 108))

    def test_unevenly_spaced_butterfly_can_lose_more_than_the_debit(self):
        risk = strategy_risk(butterfly(90, 100, 130), net_premium=2)
        assert risk.max_loss == pytest.approx(22)
        assert risk.break_evens == pytest.approx((92, 108))

    def test_order_of_the_wings_does_not_matter(self):
        assert strategy_risk(butterfly(110, 100, 90), 2) == strategy_risk(
            butterfly(90, 100, 110), 2
        )

    def test_short_calls_give_an_unlimited_loss(self):
        risk = strategy_risk([OptionLeg("call", 100, -1)], net_premium=-5)
        assert risk.max_loss == np.inf
        assert risk.max_profit == pytest.approx(5)
        assert risk.break_evens == pytest.approx((105,))

    def test_long_call_has_an_unlimited_profit(self):
        risk = strategy_risk([OptionLeg("call", 100)], net_premium=5)
        assert risk.max_profit == np.inf
        assert risk.max_loss == pytest.approx(5)
        assert risk.break_evens == pytest.approx((105,))

    def test_break_even_exactly_on_a_strike(self):
        legs = [OptionLeg("call", 90), OptionLeg("call", 110, -1)]
        assert strategy_risk(legs, net_premium=20).break_evens == ()
        legs.append(OptionLeg("call", 120))
        assert strategy_risk(legs, net_premium=10).break_evens == pytest.approx((100,))


class TestTimeButterfly:
    """Value at mid-term expiry, after the near-term call has expired."""

    def payoff(self, stock_price, near_stock_price=100.0):
        return time_butterfly_payoff(
            stock_price, 100.0, near_stock_price, 0.0, 30 / 365, 0.05, 0.3
        )

    def test_loses_without_limit_as_the_stock_rises(self):
        low, high = self.payoff(np.array([200.0, 300.0]))
        assert low < 0
        assert high - low == pytest.approx(-100, abs=1e-6)

    def test_near_term_payout_is_fixed_at_its_own_expiry(self):
        stock_prices = np.array([70.0, 100.0, 130.0])
        np.testing.assert_allclose(
            self.payoff(stock_prices, near_stock_price=110.0)
            - self.payoff(stock_prices),
            10.0,
        )


class TestDiagonalSpreadMaxLoss:
    """Worst case of a diagonal spread at near-term expiry."""

    def test_bullish_diagonal_loses_at_most_the_debit(self):
        assert diagonal_spread_max_loss(105, 100, 4, 30 / 365, 0.05) == 4

    @pytest.mark.parametrize("net_debit", [4.0, -2.0])
    def test_bearish_diagonal_matches_the_payoff_at_a_high_stock_price(self, net_debit):
        remaining = 30 / 365
        value = (
            black_scholes_call(1000.0, 110, remaining, 0.05, 0.3)
            - (1000 - 95)
            - net_debit
        )
        loss = diagonal_spread_max_loss(95, 110, net_debit, remaining, 0.05)
        assert loss == pytest.approx(-float(value))


class TestStrategyRiskZeroAtAStrike:
    """Break-evens where the profit is exactly zero at, or between, strikes."""

    def test_synthetic_forward_breaks_even_at_the_top_strike(self):
        # Long call, short put, no premium: the profit is S - 100
        legs = [OptionLeg("call", 100), OptionLeg("put", 100, -1)]
        assert strategy_risk(legs).break_evens == pytest.approx((100,))

    def test_zero_interval_between_loss_and_profit_gives_both_ends(self):
        # Risk reversal at zero cost: loses below 90, flat to 110, then gains
        legs = [OptionLeg("put", 90, -1), OptionLeg("call", 110)]
        assert strategy_risk(legs).break_evens == pytest.approx((90, 110))

    def test_touching_zero_without_changing_sign_is_not_a_break_even(self):
        # A free straddle is worth nothing at the strike and positive elsewhere
        legs = [OptionLeg("call", 100), OptionLeg("put", 100)]
        risk = strategy_risk(legs)
        assert risk.break_evens == ()
        assert str(risk.max_loss) == "0.0"
