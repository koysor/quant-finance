"""Option payoff calculations."""

from collections.abc import Iterable
from dataclasses import dataclass
from itertools import pairwise
from typing import Literal

import numpy as np
from numpy.typing import ArrayLike, NDArray

from quant_finance.pricing.black_scholes import black_scholes_call


@dataclass(frozen=True)
class OptionLeg:
    """One option position in a multi-leg strategy.

    Attributes:
        option_type: "call" or "put"
        strike: Strike price
        quantity: Number of contracts: positive for long, negative for short
    """

    option_type: Literal["call", "put"]
    strike: float
    quantity: float = 1.0


@dataclass(frozen=True)
class StrategyRisk:
    """Best case, worst case and break-even prices of a strategy at expiry.

    Attributes:
        max_profit: Largest profit; infinite if unlimited, negative if the
            strategy loses at every stock price
        max_loss: Largest loss as a positive number; infinite if unlimited,
            zero if the strategy never loses
        break_evens: Stock prices at which the profit or loss changes sign
    """

    max_profit: float
    max_loss: float
    break_evens: tuple[float, ...]


def long_call_payoff(
    stock_price: ArrayLike, strike: float, premium: float
) -> NDArray[np.float64]:
    """Calculate long call option payoff at expiration.

    Payoff = max(S_T - K, 0) - premium

    Args:
        stock_price: Stock price(s) at expiration
        strike: Strike price of the option
        premium: Premium paid for the option

    Returns:
        Payoff value(s)
    """
    return np.maximum(np.asarray(stock_price, dtype=np.float64) - strike, 0) - premium


def short_call_payoff(
    stock_price: ArrayLike, strike: float, premium: float
) -> NDArray[np.float64]:
    """Calculate short call option payoff at expiration.

    Payoff = premium - max(S_T - K, 0)

    Args:
        stock_price: Stock price(s) at expiration
        strike: Strike price of the option
        premium: Premium received for the option

    Returns:
        Payoff value(s)
    """
    return premium - np.maximum(np.asarray(stock_price, dtype=np.float64) - strike, 0)


def long_put_payoff(
    stock_price: ArrayLike, strike: float, premium: float
) -> NDArray[np.float64]:
    """Calculate long put option payoff at expiration.

    Payoff = max(K - S_T, 0) - premium

    Args:
        stock_price: Stock price(s) at expiration
        strike: Strike price of the option
        premium: Premium paid for the option

    Returns:
        Payoff value(s)
    """
    return np.maximum(strike - np.asarray(stock_price, dtype=np.float64), 0) - premium


def short_put_payoff(
    stock_price: ArrayLike, strike: float, premium: float
) -> NDArray[np.float64]:
    """Calculate short put option payoff at expiration.

    Payoff = premium - max(K - S_T, 0)

    Args:
        stock_price: Stock price(s) at expiration
        strike: Strike price of the option
        premium: Premium received for the option

    Returns:
        Payoff value(s)
    """
    return premium - np.maximum(strike - np.asarray(stock_price, dtype=np.float64), 0)


def call_break_even(strike: float, premium: float) -> float:
    """Calculate break-even price for a call option.

    Args:
        strike: Strike price
        premium: Option premium

    Returns:
        Break-even stock price
    """
    return strike + premium


def put_break_even(strike: float, premium: float) -> float:
    """Calculate break-even price for a put option.

    Args:
        strike: Strike price
        premium: Option premium

    Returns:
        Break-even stock price
    """
    return strike - premium


def strategy_payoff(
    stock_price: ArrayLike, legs: Iterable[OptionLeg], net_premium: float = 0.0
) -> NDArray[np.float64]:
    """Calculate the profit or loss of a multi-leg strategy at expiration.

    Payoff = sum(quantity * intrinsic value) - net_premium

    Args:
        stock_price: Stock price(s) at expiration
        legs: Option positions in the strategy
        net_premium: Net premium paid; negative for a net credit

    Returns:
        Payoff value(s)
    """
    price = np.asarray(stock_price, dtype=np.float64)
    payoff = np.full(price.shape, -net_premium, dtype=np.float64)
    for leg in legs:
        sign = 1 if leg.option_type == "call" else -1
        payoff += leg.quantity * np.maximum(sign * (price - leg.strike), 0)
    return payoff


def strategy_risk(legs: Iterable[OptionLeg], net_premium: float = 0.0) -> StrategyRisk:
    """Calculate the extremes of a strategy whose options share one expiry.

    The payoff is a straight line between strikes, so its extremes lie at a
    strike, at a stock price of zero, or at infinity. Reading them from the
    payoff, rather than from a textbook formula, stays correct when the strikes
    are unevenly spaced or entered out of order.

    Args:
        legs: Option positions in the strategy
        net_premium: Net premium paid; negative for a net credit

    Returns:
        Maximum profit, maximum loss and break-even prices
    """
    legs = list(legs)
    prices = np.unique([0.0, *(leg.strike for leg in legs)])
    values = strategy_payoff(prices, legs, net_premium)
    # Above the highest strike only the calls still change in value
    tail_slope = sum(leg.quantity for leg in legs if leg.option_type == "call")

    max_profit = np.inf if tail_slope > 0 else values.max()
    worst = -np.inf if tail_slope < 0 else values.min()

    return StrategyRisk(
        max_profit=float(max_profit),
        # max(-0.0, 0.0) is -0.0, which would be shown as "-0.00"
        max_loss=abs(float(max(-worst, 0.0))),
        break_evens=_sign_changes(prices, values, float(tail_slope)),
    )


def _sign_changes(
    prices: NDArray[np.float64], values: NDArray[np.float64], tail_slope: float
) -> tuple[float, ...]:
    """Stock prices at which a piecewise-linear profit changes sign.

    Args:
        prices: Zero and every strike, in ascending order
        values: Profit at each of those prices
        tail_slope: Slope of the profit above the highest strike

    Returns:
        The break-even prices, in ascending order. Where the profit is zero
        over a whole interval between a loss and a profit, both of its ends
    """
    if tail_slope != 0:
        # One more point beyond the last strike, far enough out to have crossed
        # zero if the profit ever does; the line is straight, so this is exact
        beyond = prices[-1] + 1.0 + 2.0 * abs(values[-1] / tail_slope)
        value_beyond = values[-1] + tail_slope * (beyond - prices[-1])
        prices = np.append(prices, beyond)
        values = np.append(values, value_beyond)

    # Rounding noise in the premiums must not create or hide a sign change
    signs = np.sign(np.round(values, 9))
    break_evens: list[float] = []
    for low, high in pairwise(np.flatnonzero(signs)):
        if signs[low] == signs[high]:
            continue
        if high == low + 1:
            share = values[low] / (values[low] - values[high])
            break_evens.append(
                float(prices[low] + share * (prices[high] - prices[low]))
            )
        else:
            first, last = float(prices[low + 1]), float(prices[high - 1])
            break_evens.extend([first] if first == last else [first, last])
    return tuple(break_evens)


def time_butterfly_payoff(
    stock_price: ArrayLike,
    strike: float,
    near_stock_price: float,
    net_debit: float,
    remaining_years: float,
    rate: float,
    sigma: float,
) -> NDArray[np.float64]:
    """Calculate a call time butterfly's profit or loss at mid-term expiry.

    Long one near-term call, short two mid-term calls and long one far-term
    call, all at the same strike. The near-term call has already expired, so it
    is worth a fixed amount set by the stock price on its own expiry date. The
    far-term call is priced with Black-Scholes. Interest on the near-term
    payout is ignored.

    Args:
        stock_price: Stock price(s) at mid-term expiry
        strike: Strike of all three calls
        near_stock_price: Stock price when the near-term call expired
        net_debit: Net premium paid; negative for a net credit
        remaining_years: Life left in the far-term call, in years
        rate: Continuously compounded risk-free rate
        sigma: Volatility of the far-term call

    Returns:
        Payoff value(s)
    """
    near_value = max(near_stock_price - strike, 0.0)
    far_value = black_scholes_call(stock_price, strike, remaining_years, rate, sigma)
    return far_value + strategy_payoff(
        stock_price, [OptionLeg("call", strike, -2)], net_debit - near_value
    )


def diagonal_spread_max_loss(
    near_strike: float,
    far_strike: float,
    net_debit: float,
    remaining_years: float,
    rate: float,
) -> float:
    """Calculate a call diagonal spread's maximum loss at near-term expiry.

    Short one near-term call and long one far-term call. The position is worth
    least at one of two extremes. As the stock falls to zero both calls are
    worthless and the net debit is lost. As the stock rises without limit the
    spread tends to near_strike - far_strike * exp(-rT), which is a further
    loss when the far-term strike is the higher one.

    Args:
        near_strike: Strike of the near-term call sold
        far_strike: Strike of the far-term call bought
        net_debit: Net premium paid; negative for a net credit
        remaining_years: Life left in the far-term call, in years
        rate: Continuously compounded risk-free rate

    Returns:
        Largest loss as a positive number, zero if the spread cannot lose
    """
    shortfall = max(far_strike * np.exp(-rate * remaining_years) - near_strike, 0.0)
    return float(max(net_debit + shortfall, 0.0))
