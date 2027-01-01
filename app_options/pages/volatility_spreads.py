from dataclasses import dataclass
from itertools import pairwise

import matplotlib.pyplot as plt
import numpy as np
import streamlit as st
from matplotlib.figure import Figure
from numpy.typing import NDArray
from streamlit.delta_generator import DeltaGenerator

from quant_finance.options.arbitrage import static_arbitrage_violations
from quant_finance.options.payoffs import (
    OptionLeg,
    diagonal_spread_max_loss,
    strategy_payoff,
    strategy_risk,
    time_butterfly_payoff,
)
from quant_finance.pricing.black_scholes import (
    OptionType,
    black_scholes_call,
    black_scholes_price,
)
from quant_finance.pricing.parity import parity_difference

st.set_page_config(page_title="Volatility Spreads", page_icon="📈", layout="wide")

RATE = 0.05  # Risk-free rate used for pricing throughout the page
# Time assumed left on the longer-dated option when the nearer one expires
REMAINING_FAR_YEARS = 30 / 365
# Calls bought and sold in each ratio spread
RATIOS = {"1:2": (1, 2), "1:3": (1, 3), "2:3": (2, 3)}

# Strategies whose options all share one expiry: their premiums default to
# Black-Scholes prices and are checked for static arbitrage
SAME_EXPIRY = {
    "Straddle",
    "Strangle",
    "Butterfly",
    "Condor",
    "Ratio Spread",
    "Christmas Tree",
}


def premium_input(label: str, option_type: OptionType, strike: float) -> float:
    """Premium input defaulting to the Black-Scholes price of the option."""
    fair = float(
        black_scholes_price(
            spot_price, strike, expiry_years, RATE, market_vol, option_type=option_type
        )
    )
    return st.number_input(
        label,
        min_value=0.0,
        value=round(fair, 2),
        step=0.5,
        help=f"Black-Scholes price: {fair:.2f}",
    )


def warn_if_arbitrage(strikes: list[float], premiums: list[float]) -> None:
    """Show a warning for each static arbitrage in a set of call premiums."""
    # Allow for the default premiums being rounded to the penny
    violations = static_arbitrage_violations(strikes, premiums, "call", tol=0.015)
    if violations:
        st.warning(
            "**These premiums allow arbitrage**, so no market would quote them:\n- "
            + "\n- ".join(violations)
        )


@dataclass(frozen=True)
class Marker:
    """A vertical line marking a price, such as a strike, on a payoff chart."""

    price: float
    label: str
    colour: str = "red"
    line_style: str = "--"
    alpha: float | None = None


def plot_payoff(
    stock_prices: NDArray[np.float64],
    payoff: NDArray[np.float64],
    markers: list[Marker],
    *,
    title: str,
    line_label: str,
    xlabel: str = "Stock Price at Expiration",
    legend_font_size: float | None = None,
) -> Figure:
    """Profit and loss against stock price, shaded green for profit, red for loss."""
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(stock_prices, payoff, "b-", linewidth=2, label=line_label)
    ax.axhline(y=0, color="black", linestyle="-", linewidth=0.5)
    for marker in markers:
        ax.axvline(
            x=marker.price,
            color=marker.colour,
            linestyle=marker.line_style,
            linewidth=1,
            alpha=marker.alpha,
            label=marker.label,
        )
    for shaded, colour in ((payoff > 0, "green"), (payoff < 0, "red")):
        ax.fill_between(stock_prices, payoff, 0, where=shaded, alpha=0.3, color=colour)
    ax.set_xlabel(xlabel)
    ax.set_ylabel("Profit/Loss")
    ax.set_title(title, fontsize=14, fontweight="bold")
    ax.legend(loc="best", fontsize=legend_font_size)
    ax.grid(True, alpha=0.3)
    return fig


def show_chart_beside_text(fig: Figure) -> DeltaGenerator:
    """Draw the chart in a wide left column and return the column for its text."""
    chart_col, text_col = st.columns([3, 2])
    with chart_col:
        st.pyplot(fig)
        plt.close(fig)
    return text_col


def warn_if_unordered(strikes: list[float]) -> None:
    """Warn when the strikes are not in the ascending order the strategy needs."""
    if any(low >= high for low, high in pairwise(strikes)):
        st.warning(
            "The strikes are not in ascending order, so this is no longer the named "
            "strategy. The figures describe the position as entered."
        )


def money(amount: float) -> str:
    """Format a profit or loss limit, which may be unlimited."""
    return "Unlimited" if np.isinf(amount) else f"£{amount:.2f}"


def show_straddle() -> None:
    """Straddle: inputs, payoff chart and explanation."""
    with col1:
        strike = st.number_input(
            "Strike Price (ATM)",
            min_value=1.0,
            value=100.0,
            step=1.0,
            help="Strike price for both call and put (typically ATM).",
        )
    with col2:
        call_premium = premium_input("Call Premium", "call", strike)
        put_premium = premium_input("Put Premium", "put", strike)

    # A call and a put on the same strike and expiry must satisfy put-call parity
    parity_gap = float(
        parity_difference(
            call_premium, put_premium, spot_price, strike, expiry_years, RATE
        )
    )
    if abs(parity_gap) > 0.015:  # allow for premiums rounded to the penny
        cheap, dear = ("put", "call") if parity_gap > 0 else ("call", "put")
        st.warning(
            f"**These premiums break put-call parity** by £{abs(parity_gap):.2f}: the {dear} "
            f"is dear relative to the {cheap}. Selling the {dear} and buying the {cheap}, "
            "hedged with the stock and cash, would lock in that amount."
        )

    total_premium = call_premium + put_premium
    stock_prices = np.linspace(strike * 0.5, strike * 1.5, 200)

    # Long straddle payoff
    payoff = strategy_payoff(
        stock_prices,
        [OptionLeg("call", strike), OptionLeg("put", strike)],
        total_premium,
    )

    break_even_lower = strike - total_premium
    break_even_upper = strike + total_premium

    markers = [
        Marker(strike, f"Strike: {strike:.0f}"),
        Marker(break_even_lower, f"BE Lower: {break_even_lower:.2f}", colour="green"),
        Marker(
            break_even_upper,
            f"BE Upper: {break_even_upper:.2f}",
            colour="green",
            line_style=":",
        ),
    ]
    fig = plot_payoff(
        stock_prices,
        payoff,
        markers,
        title="Long Straddle Profit at Expiry",
        line_label="Straddle P/L",
    )

    with show_chart_beside_text(fig):
        st.markdown("#### Strategy Explanation")
        st.markdown("""
A **Straddle** involves buying both a call and a put option at the same strike price and expiration date.

**When to use:** Traders use straddles when they expect significant price movement but are uncertain
about the direction. Common before earnings announcements or major economic events.

**How traders profit:**
- The stock must move significantly in either direction beyond the break-even points
- Profit is unlimited if the stock rises substantially
- Profit is substantial (but capped at strike - premium) if the stock falls to zero

**Risk:** Maximum loss equals the total premium paid, occurring when the stock closes exactly at the strike price.
        """)

        st.latex(
            r"\text{Profit} = \max(S_T - K, 0) + \max(K - S_T, 0) - \text{Premium}"
        )
        st.markdown(f"**Max Loss:** £{total_premium:.2f} (total premium paid)")
        st.markdown(
            f"**Break-even Points:** £{break_even_lower:.2f} and £{break_even_upper:.2f}"
        )


def show_strangle() -> None:
    """Strangle: inputs, payoff chart and explanation."""
    with col1:
        put_strike = st.number_input(
            "Put Strike (Lower)",
            min_value=1.0,
            value=95.0,
            step=1.0,
            help="Strike price for the put option (OTM).",
        )
        call_strike = st.number_input(
            "Call Strike (Higher)",
            min_value=1.0,
            value=105.0,
            step=1.0,
            help="Strike price for the call option (OTM).",
        )
    with col2:
        call_premium = premium_input("Call Premium", "call", call_strike)
        put_premium = premium_input("Put Premium", "put", put_strike)

    total_premium = call_premium + put_premium
    warn_if_unordered([put_strike, call_strike])
    stock_prices = np.linspace(
        min(put_strike, call_strike) * 0.5, max(put_strike, call_strike) * 1.5, 200
    )

    legs = [OptionLeg("call", call_strike), OptionLeg("put", put_strike)]
    payoff = strategy_payoff(stock_prices, legs, total_premium)
    # Read from the payoff, because a put strike above the call strike changes both
    risk = strategy_risk(legs, total_premium)

    markers = [
        Marker(put_strike, f"Put Strike: {put_strike:.0f}"),
        Marker(call_strike, f"Call Strike: {call_strike:.0f}", line_style=":"),
        *(
            Marker(price, f"Break-even: {price:.2f}", colour="green")
            for price in risk.break_evens
        ),
    ]
    fig = plot_payoff(
        stock_prices,
        payoff,
        markers,
        title="Long Strangle Profit at Expiry",
        line_label="Strangle P/L",
    )

    with show_chart_beside_text(fig):
        st.markdown("#### Strategy Explanation")
        st.markdown("""
A **Strangle** involves buying an OTM call and an OTM put with the **same expiration** but **different strike prices**.

**When to use:** Similar to a straddle but cheaper, used when expecting large price movement in either
direction. The stock needs to move further to profit compared to a straddle.

**How traders profit:**
- Lower cost than a straddle means smaller potential loss
- Requires larger price movement to reach profitability
- Unlimited profit potential on the upside, substantial on the downside

**Risk:** Maximum loss is the total premium paid, occurring if the stock stays between the two strikes.
If the put strike is above the call strike (a "guts"), one option always pays, so the loss is smaller:
the premium less the gap between the strikes.
        """)

        st.latex(
            r"\text{Profit} = \max(S_T - K_{call}, 0) + \max(K_{put} - S_T, 0) - \text{Premium}"
        )
        st.markdown(f"**Max Loss:** {money(risk.max_loss)}")
        break_evens = " and ".join(f"£{price:.2f}" for price in risk.break_evens)
        st.markdown(f"**Break-even Points:** {break_evens or 'None'}")

    st.info(
        "A straddle uses a call and a put with the same strike; a strangle uses a call and a put with different strikes, both on the same expiry. Straddles cost more but need less movement to profit, while strangles are cheaper but require a bigger move.  "
        "\n- Straddles are more expensive because both options are at-the-money, so they have higher premiums. "
        "\n- Strangles are cheaper because both options are out-of-the-money and have lower premiums. "
    )


def show_butterfly() -> None:
    """Butterfly: inputs, payoff chart and explanation."""
    with col1:
        lower_strike = st.number_input(
            "Lower Strike (K1)",
            min_value=1.0,
            value=90.0,
            step=1.0,
        )
        middle_strike = st.number_input(
            "Middle Strike (K2)",
            min_value=1.0,
            value=100.0,
            step=1.0,
        )
        upper_strike = st.number_input(
            "Upper Strike (K3)",
            min_value=1.0,
            value=110.0,
            step=1.0,
        )
    with col2:
        lower_premium = premium_input("Lower Call Premium (Buy)", "call", lower_strike)
        middle_premium = premium_input(
            "Middle Call Premium (Sell x2)", "call", middle_strike
        )
        upper_premium = premium_input("Upper Call Premium (Buy)", "call", upper_strike)

    warn_if_arbitrage(
        [lower_strike, middle_strike, upper_strike],
        [lower_premium, middle_premium, upper_premium],
    )
    net_debit = lower_premium - 2 * middle_premium + upper_premium
    strikes = [lower_strike, middle_strike, upper_strike]
    warn_if_unordered(strikes)
    stock_prices = np.linspace(min(strikes) * 0.7, max(strikes) * 1.3, 200)

    # Long butterfly: +1 K1 call, -2 K2 calls, +1 K3 call
    legs = [
        OptionLeg("call", lower_strike),
        OptionLeg("call", middle_strike, -2),
        OptionLeg("call", upper_strike),
    ]
    payoff = strategy_payoff(stock_prices, legs, net_debit)
    risk = strategy_risk(legs, net_debit)

    markers = [
        Marker(lower_strike, f"K1: {lower_strike:.0f}", alpha=0.7),
        Marker(middle_strike, f"K2: {middle_strike:.0f}", line_style="-"),
        Marker(upper_strike, f"K3: {upper_strike:.0f}", line_style=":", alpha=0.7),
    ]
    fig = plot_payoff(
        stock_prices,
        payoff,
        markers,
        title="Long Butterfly Spread Profit at Expiry",
        line_label="Butterfly P/L",
    )

    with show_chart_beside_text(fig):
        st.markdown("#### Strategy Explanation")
        st.markdown("""
**Butterfly Spread** combines a bull spread and a bear spread with three strike prices.
Buy 1 call at K1, sell 2 calls at K2, buy 1 call at K3 (where K1 < K2 < K3).

**When to use:** When you expect the stock to stay near the middle strike price (low volatility expectation).
Ideal when implied volatility is high and expected to decrease.

**How traders profit:**
- Maximum profit occurs when the stock closes exactly at the middle strike
- Profits from time decay if the stock stays range-bound
- Limited risk strategy with defined maximum loss

**Risk:** With equally spaced strikes, the maximum loss is the net premium paid (net debit), occurring if the
stock moves significantly in either direction. Uneven spacing changes it, so the figures below are read from the payoff.
        """)

        st.markdown(f"**Net Debit:** £{net_debit:.2f}")
        st.markdown(f"**Max Profit:** {money(risk.max_profit)}")
        st.markdown(f"**Max Loss:** {money(risk.max_loss)}")
        break_evens = " and ".join(f"£{price:.2f}" for price in risk.break_evens)
        st.markdown(f"**Break-even Points:** {break_evens or 'None'}")


def show_condor() -> None:
    """Condor: inputs, payoff chart and explanation."""
    with col1:
        k1 = st.number_input("Strike K1 (Lowest)", min_value=1.0, value=85.0, step=1.0)
        k2 = st.number_input("Strike K2", min_value=1.0, value=95.0, step=1.0)
        k3 = st.number_input("Strike K3", min_value=1.0, value=105.0, step=1.0)
        k4 = st.number_input(
            "Strike K4 (Highest)", min_value=1.0, value=115.0, step=1.0
        )
    with col2:
        p1 = premium_input("K1 Call Premium (Buy)", "call", k1)
        p2 = premium_input("K2 Call Premium (Sell)", "call", k2)
        p3 = premium_input("K3 Call Premium (Sell)", "call", k3)
        p4 = premium_input("K4 Call Premium (Buy)", "call", k4)

    warn_if_arbitrage([k1, k2, k3, k4], [p1, p2, p3, p4])
    net_debit = p1 - p2 - p3 + p4
    warn_if_unordered([k1, k2, k3, k4])
    stock_prices = np.linspace(
        min(k1, k2, k3, k4) * 0.7, max(k1, k2, k3, k4) * 1.3, 200
    )

    # Long condor: +1 K1 call, -1 K2 call, -1 K3 call, +1 K4 call
    legs = [
        OptionLeg("call", k1),
        OptionLeg("call", k2, -1),
        OptionLeg("call", k3, -1),
        OptionLeg("call", k4),
    ]
    payoff = strategy_payoff(stock_prices, legs, net_debit)
    risk = strategy_risk(legs, net_debit)

    markers = [
        Marker(k, f"K{i}: {k:.0f}", alpha=0.6)
        for i, k in enumerate((k1, k2, k3, k4), start=1)
    ]
    fig = plot_payoff(
        stock_prices,
        payoff,
        markers,
        title="Long Condor Spread Profit at Expiry",
        line_label="Condor P/L",
        legend_font_size=8,
    )

    with show_chart_beside_text(fig):
        st.markdown("#### Strategy Explanation")
        st.markdown("""
**Condor Spread** uses four strike prices: Buy K1 call, sell K2 call, sell K3 call, buy K4 call.
Similar to a butterfly but with a wider profit zone.

**When to use:** When expecting low volatility and the stock to remain within a range.
Offers a wider profit zone than a butterfly but lower maximum profit.

**How traders profit:**
- Maximum profit when stock stays between K2 and K3
- Wider "sweet spot" compared to butterfly
- Benefits from time decay when stock is in the profit zone

**Risk:** When K2 - K1 equals K4 - K3, the maximum loss is the net debit paid. Uneven spacing changes it,
so the figures below are read from the payoff.
        """)

        st.markdown(f"**Net Debit:** £{net_debit:.2f}")
        st.markdown(f"**Max Profit:** {money(risk.max_profit)}")
        st.markdown(f"**Max Loss:** {money(risk.max_loss)}")


def show_ratio_spread() -> None:
    """Ratio Spread: inputs, payoff chart and explanation."""
    with col1:
        lower_strike = st.number_input(
            "Lower Strike (Buy)",
            min_value=1.0,
            value=100.0,
            step=1.0,
        )
        upper_strike = st.number_input(
            "Upper Strike (Sell)",
            min_value=1.0,
            value=110.0,
            step=1.0,
        )
        ratio = st.selectbox("Ratio (Buy:Sell)", list(RATIOS), index=0)
    with col2:
        lower_premium = premium_input("Lower Call Premium", "call", lower_strike)
        upper_premium = premium_input("Upper Call Premium", "call", upper_strike)

    warn_if_arbitrage([lower_strike, upper_strike], [lower_premium, upper_premium])
    warn_if_unordered([lower_strike, upper_strike])

    buy_qty, sell_qty = RATIOS[ratio]

    net_credit = sell_qty * upper_premium - buy_qty * lower_premium
    stock_prices = np.linspace(lower_strike * 0.7, upper_strike * 1.5, 200)

    # Ratio call spread
    payoff = strategy_payoff(
        stock_prices,
        [
            OptionLeg("call", lower_strike, buy_qty),
            OptionLeg("call", upper_strike, -sell_qty),
        ],
        -net_credit,
    )

    markers = [
        Marker(lower_strike, f"Buy Strike: {lower_strike:.0f}"),
        Marker(upper_strike, f"Sell Strike: {upper_strike:.0f}", colour="orange"),
    ]
    fig = plot_payoff(
        stock_prices,
        payoff,
        markers,
        title=f"Ratio Call Spread ({buy_qty}:{sell_qty}) Profit at Expiry",
        line_label="Ratio Spread P/L",
    )

    with show_chart_beside_text(fig):
        st.markdown("#### Strategy Explanation")
        st.markdown(f"""
**Ratio Spread** involves buying calls at one strike and selling more calls at a higher strike.
In this {buy_qty}:{sell_qty} ratio, you buy {buy_qty} call(s) at the lower strike and sell {sell_qty} call(s) at the upper strike.

**When to use:** When you're moderately bullish but want to reduce cost or create a credit.
Best when you expect the stock to rise to the short strike but not exceed it significantly.

**How traders profit:**
- Maximum profit at the upper strike price
- Can be established for a credit if premium received exceeds premium paid
- Profits from moderate upward movement

**Risk:** Unlimited risk above the upper strike due to the extra short calls.
This strategy requires careful risk management.
        """)

        st.markdown(
            f"**Net Credit/Debit:** £{net_credit:.2f} ({'Credit' if net_credit > 0 else 'Debit'})"
        )
        st.markdown(f"**Max Profit:** At upper strike £{upper_strike:.0f}")
        st.markdown("**Risk:** Unlimited above upper strike")


def show_christmas_tree() -> None:
    """Christmas Tree: inputs, payoff chart and explanation."""
    with col1:
        k1 = st.number_input("Strike K1 (Buy 1)", min_value=1.0, value=95.0, step=1.0)
        k2 = st.number_input("Strike K2 (Sell 1)", min_value=1.0, value=100.0, step=1.0)
        k3 = st.number_input("Strike K3 (Sell 1)", min_value=1.0, value=105.0, step=1.0)
    with col2:
        p1 = premium_input("K1 Premium (Buy)", "call", k1)
        p2 = premium_input("K2 Premium (Sell)", "call", k2)
        p3 = premium_input("K3 Premium (Sell)", "call", k3)

    warn_if_arbitrage([k1, k2, k3], [p1, p2, p3])
    net_debit = p1 - p2 - p3
    warn_if_unordered([k1, k2, k3])
    stock_prices = np.linspace(min(k1, k2, k3) * 0.7, max(k1, k2, k3) * 1.4, 200)

    # Christmas tree: +1 K1 call, -1 K2 call, -1 K3 call
    legs = [
        OptionLeg("call", k1),
        OptionLeg("call", k2, -1),
        OptionLeg("call", k3, -1),
    ]
    payoff = strategy_payoff(stock_prices, legs, net_debit)
    risk = strategy_risk(legs, net_debit)

    markers = [
        Marker(k1, f"K1 (Buy): {k1:.0f}", colour="green"),
        Marker(k2, f"K2 (Sell): {k2:.0f}"),
        Marker(k3, f"K3 (Sell): {k3:.0f}", line_style=":"),
    ]
    fig = plot_payoff(
        stock_prices,
        payoff,
        markers,
        title="Christmas Tree Spread Profit at Expiry",
        line_label="Christmas Tree P/L",
    )

    with show_chart_beside_text(fig):
        st.markdown("#### Strategy Explanation")
        st.markdown("""
**Christmas Tree** (also called a Ladder) involves buying one call at a lower strike and
selling calls at two different higher strikes. The profit diagram resembles a Christmas tree shape.

**When to use:** When moderately bullish with a specific price target in mind and confident that the stock
will not rise far beyond it. It gives no protection against a strong rally.

**How traders profit:**
- Maximum profit is achieved anywhere between K2 and K3
- Lower cost than a simple bull spread
- Can sometimes be established for a credit

**Risk:** Unlimited risk if the stock rises significantly above K3.
Loss also possible if stock stays below K1.
        """)

        st.markdown(
            f"**Net Debit/Credit:** £{net_debit:.2f} ({'Debit' if net_debit > 0 else 'Credit'})"
        )
        st.markdown(f"**Max Profit:** {money(risk.max_profit)}")
        st.markdown("**Risk:** Unlimited above K3")


def show_calendar_spread() -> None:
    """Calendar Spread: inputs, payoff chart and explanation."""
    with col1:
        strike = st.number_input(
            "Strike Price",
            min_value=1.0,
            value=100.0,
            step=1.0,
            help="Same strike for both options",
        )
    with col2:
        near_premium = st.number_input(
            "Near-term Premium (Sell)", min_value=0.0, value=3.0, step=0.5
        )
        far_premium = st.number_input(
            "Far-term Premium (Buy)", min_value=0.0, value=6.0, step=0.5
        )
        iv_far = st.slider("Far-term IV (%)", 10, 100, 35) / 100

    net_debit = far_premium - near_premium
    stock_prices = np.linspace(strike * 0.7, strike * 1.3, 200)

    # Near-term option is at expiry (intrinsic value only)
    near_payoff = strategy_payoff(
        stock_prices, [OptionLeg("call", strike, -1)]
    )  # Short call at expiry

    # Far-term option still has time value
    far_value = black_scholes_call(
        stock_prices, strike, REMAINING_FAR_YEARS, RATE, iv_far
    )

    payoff = near_payoff + far_value - net_debit

    markers = [
        Marker(strike, f"Strike: {strike:.0f}"),
    ]
    fig = plot_payoff(
        stock_prices,
        payoff,
        markers,
        title="Calendar Spread Profit (at near-term expiry)",
        line_label="Calendar Spread P/L",
        xlabel="Stock Price at Near-term Expiration",
    )

    with show_chart_beside_text(fig):
        st.markdown("#### Strategy Explanation")
        st.markdown("""
**Calendar Spread** (Time Spread) involves selling a near-term option and buying a longer-term
option at the same strike price. Also known as a horizontal spread.

**When to use:** When expecting the stock to stay near the strike price and volatility to increase.
Profits from the faster time decay of the near-term option.

**How traders profit:**
- Near-term option decays faster than far-term option
- Maximum profit when stock is at the strike at near-term expiration
- Can also profit from increasing implied volatility

**Risk:** Loss if stock moves significantly away from strike or if implied volatility decreases.
        """)

        st.markdown(f"**Net Debit:** £{net_debit:.2f}")
        st.markdown(
            f"**Max Profit:** At strike price £{strike:.0f} at near-term expiration"
        )
        st.markdown("**Max Loss:** Limited to net debit paid")


def show_time_butterfly() -> None:
    """Time Butterfly: inputs, payoff chart and explanation."""
    with col1:
        strike = st.number_input(
            "Strike Price",
            min_value=1.0,
            value=100.0,
            step=1.0,
        )
    with col2:
        near_premium = st.number_input(
            "Near-term Premium (Buy)", min_value=0.0, value=2.0, step=0.5
        )
        mid_premium = st.number_input(
            "Mid-term Premium (Sell x2)", min_value=0.0, value=4.0, step=0.5
        )
        far_premium = st.number_input(
            "Far-term Premium (Buy)", min_value=0.0, value=6.0, step=0.5
        )
        iv = st.slider("Implied Volatility (%)", 10, 100, 30) / 100
    with col1:
        near_stock_price = st.number_input(
            "Stock Price at Near-term Expiry",
            min_value=1.0,
            value=strike,
            step=1.0,
            help="Fixes what the near-term call paid out before the date charted.",
        )

    net_debit = near_premium - 2 * mid_premium + far_premium
    stock_prices = np.linspace(strike * 0.7, strike * 1.3, 200)

    # The near-term call has expired by now, so only its payout remains
    payoff = time_butterfly_payoff(
        stock_prices,
        strike,
        near_stock_price,
        net_debit,
        REMAINING_FAR_YEARS,
        RATE,
        iv,
    )

    markers = [
        Marker(strike, f"Strike: {strike:.0f}"),
    ]
    fig = plot_payoff(
        stock_prices,
        payoff,
        markers,
        title="Time Butterfly Profit",
        line_label="Time Butterfly P/L",
        xlabel="Stock Price at Mid-term Expiration",
    )

    with show_chart_beside_text(fig):
        st.markdown("#### Strategy Explanation")
        st.markdown("""
**Time Butterfly** combines calendar spreads using three expiration dates at the same strike.
Buy near-term, sell 2x mid-term, buy far-term options.

**When to use:** When expecting the stock to stay at the strike price through multiple time periods.
A more complex time decay play than a simple calendar spread.

**How traders profit:**
- Profits from differential time decay across three expirations
- Maximum profit typically at mid-term expiration when stock is at strike
- Can profit from specific volatility term structure scenarios

**Risk:** Not limited to the net premium. Once the near-term call has expired, two short calls are covered
by only one long call, so the loss from a sharp rise has no upper limit.
        """)

        st.markdown(f"**Net Debit:** £{net_debit:.2f}")
        st.markdown("**Best case:** Stock at strike at mid-term expiration")
        st.markdown("**Max Loss:** Unlimited if the stock rises sharply")


def show_diagonal_spreads() -> None:
    """Diagonal spread: inputs, payoff chart and explanation."""
    with col1:
        near_strike = st.number_input(
            "Near-term Strike (Sell)",
            min_value=1.0,
            value=105.0,
            step=1.0,
        )
        far_strike = st.number_input(
            "Far-term Strike (Buy)",
            min_value=1.0,
            value=100.0,
            step=1.0,
        )
    with col2:
        near_premium = st.number_input(
            "Near-term Premium (Sell)", min_value=0.0, value=3.0, step=0.5
        )
        far_premium = st.number_input(
            "Far-term Premium (Buy)", min_value=0.0, value=7.0, step=0.5
        )
        iv = st.slider("Implied Volatility (%)", 10, 100, 30) / 100

    net_debit = far_premium - near_premium
    stock_prices = np.linspace(far_strike * 0.7, near_strike * 1.4, 200)

    # At near-term expiry
    near_payoff = strategy_payoff(stock_prices, [OptionLeg("call", near_strike, -1)])

    # Far-term option still has time value
    far_value = black_scholes_call(
        stock_prices, far_strike, REMAINING_FAR_YEARS, RATE, iv
    )

    payoff = near_payoff + far_value - net_debit

    markers = [
        Marker(near_strike, f"Near Strike: {near_strike:.0f}", colour="orange"),
        Marker(far_strike, f"Far Strike: {far_strike:.0f}", colour="blue"),
    ]
    fig = plot_payoff(
        stock_prices,
        payoff,
        markers,
        title="Diagonal Spread Profit",
        line_label="Diagonal Spread P/L",
        xlabel="Stock Price at Near-term Expiration",
    )

    with show_chart_beside_text(fig):
        st.markdown("#### Strategy Explanation")
        st.markdown("""
**Diagonal Spread** combines elements of vertical and calendar spreads by using different
strikes AND different expirations. Sell near-term option at one strike, buy far-term at another.

**When to use:** When you have a directional bias combined with a time decay view.
- Bullish diagonal: Buy lower strike far-term, sell higher strike near-term
- Bearish diagonal: Buy higher strike far-term, sell lower strike near-term

**How traders profit:**
- Combines directional movement with time decay
- Near-term option decays faster, potentially expiring worthless
- Far-term option can be sold or exercised for profit

**Risk:** More complex risk profile than simple spreads.
Loss if stock moves significantly against the position or IV collapses. When the strike bought is above the
strike sold, the loss can be far larger than the net debit.
        """)

        st.markdown(f"**Net Debit:** £{net_debit:.2f}")
        st.markdown(
            f"**Ideal scenario:** Stock at near-term strike ({near_strike:.0f}) at near-term expiry"
        )
        max_loss = diagonal_spread_max_loss(
            near_strike, far_strike, net_debit, REMAINING_FAR_YEARS, RATE
        )
        st.markdown(f"**Max Loss at near-term expiry:** £{max_loss:.2f}")


STRATEGIES = {
    "Straddle": show_straddle,
    "Strangle": show_strangle,
    "Butterfly": show_butterfly,
    "Condor": show_condor,
    "Ratio Spread": show_ratio_spread,
    "Christmas Tree": show_christmas_tree,
    "Calendar Spread": show_calendar_spread,
    "Time Butterfly": show_time_butterfly,
    "Diagonal Spreads": show_diagonal_spreads,
}

st.header("Volatility Spreads")

with st.expander("Terms used on this page"):
    st.markdown(
        r"""
- **Volatility spread**: a combination of options whose profit depends mainly on how far the share price moves, not on which way
- **Call / put**: the right to buy / sell a share at the **strike** price, until **expiry**
- **Premium**: the price of an option; a **net debit** means the combination costs money to set up, a **net credit** that it pays you
- **Long / short**: bought / sold
- **ATM / OTM**: at the money: share price at the strike / out of the money: exercising now would pay nothing
- **Break-even**: the share price at which there is neither profit nor loss
- **Volatility / implied volatility (IV)**: how much the share price varies in a year / the volatility that makes a pricing model match the option's market price
- **Time decay**: the value an option loses as expiry approaches
- **Near-, mid- and far-term**: the sooner and later expiry dates
- **Bull / bear spread**: a pair of options that gains if the price rises / falls
- **Vertical / horizontal spread**: options differing in strike / in expiry
- **Term structure**: how implied volatility differs between expiry dates
- **Rally**: a sharp rise in the price
- **Arbitrage and put-call parity**: a profit with no cost and no risk, and the price link between a call and a put that rules it out
"""
    )


strategy = st.selectbox(
    "Volatility Spreads",
    list(STRATEGIES),
    index=0,
    help="Select a volatility spread strategy to visualise.",
)

st.divider()

# Common parameters
col1, col2 = st.columns(2)

if strategy in SAME_EXPIRY:
    with col1:
        spot_price = st.number_input(
            "Current Stock Price",
            min_value=1.0,
            value=100.0,
            step=1.0,
            help="Current price of the underlying stock.",
        )
    with col2:
        market_vol = (
            st.slider(
                "Volatility for Default Premiums (%)",
                5,
                100,
                25,
                help="Each premium below defaults to its Black-Scholes price at this volatility, "
                f"the expiry below and a {RATE:.0%} risk-free rate. Change a premium to see the "
                "effect of mispricing.",
            )
            / 100
        )
        days_to_expiry = st.slider("Days to Expiry", 1, 365, 60)
    expiry_years = days_to_expiry / 365

STRATEGIES[strategy]()

st.caption(
    "Natenberg, S. (2015). 'Option Volatility and Pricing', 2nd ed. McGraw-Hill. | "
    "Hull, J.C. (2022). 'Options, Futures, and Other Derivatives', 11th ed. Pearson."
)
