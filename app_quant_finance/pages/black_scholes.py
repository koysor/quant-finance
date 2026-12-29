import streamlit as st
from streamlit.delta_generator import DeltaGenerator

from quant_finance.pricing.black_scholes import (
    OptionType,
    black_scholes_d1_d2,
    black_scholes_price,
)
from quant_finance.pricing.black_scholes_latex import d1_latex, d2_latex

st.set_page_config(page_title="Black-Scholes Model", page_icon="📊", layout="wide")


def show_substituted_formulae(
    spot: float,
    strike: float,
    expiry: float,
    rate: float,
    sigma: float,
    dividend: float,
) -> None:
    """Show the pricing formulae with the calculator's values substituted in."""
    d1, d2 = black_scholes_d1_d2(spot, strike, expiry, rate, sigma, dividend)
    call, put = (
        black_scholes_price(
            spot, strike, expiry, rate, sigma, dividend, option_type=option_type
        )
        for option_type in ("call", "put")
    )
    discounted_spot = rf"{spot:.2f} \, e^{{-{dividend:.4f} \times {expiry:.2f}}}"
    discounted_strike = rf"{strike:.2f} \, e^{{-{rate:.4f} \times {expiry:.2f}}}"

    args = (spot, strike, expiry, rate, sigma, dividend)
    st.latex(d1_latex(*args))
    st.latex(d2_latex(*args))
    st.latex(
        rf"C = {discounted_spot} \, N({d1:.4f}) "
        rf"- {discounted_strike} \, N({d2:.4f}) = \pounds {call:.2f}"
    )
    # Format the negated numbers, so a negative d never shows as "--0.35"
    st.latex(
        rf"P = {discounted_strike} \, N({-d2:.4f}) "
        rf"- {discounted_spot} \, N({-d1:.4f}) = \pounds {put:.2f}"
    )
    st.caption(
        "Rates and volatility are shown as decimals. The prices are calculated from "
        "unrounded values, so working from the rounded figures above can differ slightly."
    )


st.header("Black-Scholes Model")


st.write(
    "The Black-Scholes model can be used to calculate the theoretical price of European call and put options."
)
st.write(
    "The model assumes that the stock price follows a geometric Brownian motion with constant volatility and interest rate. "
    "The Black-Scholes equation is a **partial differential equation** (PDE) that governs the price evolution of "
    "financial derivatives, such as options. "
    "It models the price $V(t,S)$ of an option as a function of the underlying asset price $S$ and time $t$."
)

st.write(
    "It can help us determine the fair price of an option using mathematics that predicts how stock prices could change over time.  "
)


st.markdown("#### Assumptions")

st.markdown(
    r"""
- The stock price follows geometric Brownian motion, so the price at expiry is lognormal
- The volatility $\sigma$, risk-free rate $r$ and dividend yield $q$ are constant
- Trading is continuous, with no transaction costs, taxes or limits on short selling
- Money can be lent and borrowed at the same rate $r$
- There is no arbitrage
- The option is European, so it can be exercised only at expiry

Real markets break most of these. The clearest sign is the volatility smile: the $\sigma$ that
matches market prices varies with strike and expiry.
"""
)

st.markdown("#### The Black-Scholes Partial Differential Equation (PDE)")

st.write("For a stock that pays no dividends:")

latex_code = r"""
\frac{\partial V}{\partial t} + \frac{1}{2} \sigma^2 S^2 \frac{\partial^2 V}{\partial S^2} + r S \frac{\partial V}{\partial S} - r V = 0"""
st.code(latex_code, language="latex")
st.latex(latex_code)

st.write("Where:")
st.write("- $V(t,S)$ is the option price as a function of time $t$ and stock price $S$")
st.write(r"- $\sigma$ is the volatility of the underlying stock")
st.write("- $r$ is the risk-free interest rate")
st.write(
    r"- $\frac{\partial V}{\partial t}$ is the partial derivative of $V$ with respect to time"
)
st.write(
    r"- $\frac{\partial V}{\partial S}$ is the partial derivative of $V$ with respect to stock price"
)
st.write(
    r"- $\frac{\partial^2 V}{\partial S^2}$ is the second partial derivative of $V$ with respect to stock price"
)


st.write("Explanation of the terms:")

st.latex(r"\frac{\partial V}{\partial t}")
st.write(
    "The **rate of change of the option price with respect to time** (time decay).  "
    "How the option's value changes as time passes, with the stock price fixed.  It is usually negative "
    "for an option you hold, but can be positive, for example for a deep in-the-money European put."
)

st.latex(r"\frac{1}{2} \sigma^2 S^2 \frac{\partial^2 V}{\partial S^2}")
st.write(
    "The effect of **volatility** and **curvature** (convexity) of the option price with respect "
    "to stock price changes.  This term accounts for how the option price reacts to the uncertainty of stock price movements"
    " capturing the risk related to price fluctuations."
)

st.latex(r"r S \frac{\partial V}{\partial S} ")
st.write(
    r"The **interest on the money tied up in the hedge**.  Holding $\frac{\partial V}{\partial S}$ shares "
    "offsets the option's sensitivity (delta) to the stock price, and those shares cost "
    r"$S \frac{\partial V}{\partial S}$ to buy.  The stock's expected return does not appear."
)

st.latex(r"- r V")
st.write(
    "The **cost of carrying or financing the option's price**, discounted at the risk-free rate. "
    "This term accounts for the fact that money tied up in the option could have earned interest elsewhere."
)

st.write(
    "The four terms sum to zero in the Black-Scholes equation, reflecting a fair, no-arbitrage price "
    "for the option given the underlying assumptions."
)

st.markdown("#### Pricing Formulas")

st.write(
    "Solving the equation with the payoff at expiry as the boundary condition gives the prices "
    "of a European call $C$ and put $P$, for a time to expiry $T$ and strike $K$:"
)

latex_prices = r"""
    C = S e^{-qT} N(d_1) - K e^{-rT} N(d_2) \\ \\
    P = K e^{-rT} N(-d_2) - S e^{-qT} N(-d_1) \\ \\
    d_1 = \frac{\ln(S/K) + (r - q + \frac{1}{2}\sigma^2) T}{\sigma \sqrt{T}} \\ \\
    d_2 = d_1 - \sigma \sqrt{T}
    """
st.code(latex_prices, language="latex")
st.latex(latex_prices)

st.write(
    "$N$ is the standard normal cumulative distribution function.  $N(d_2)$ is the risk-neutral "
    "probability that a call finishes in the money."
)

st.markdown("#### Calculator")

col1, col2, col3 = st.columns(3)
with col1:
    strike = st.number_input("Strike Price (K)", min_value=1.0, value=100.0, step=1.0)
    spot = st.number_input(
        "Current Stock Price (S)", min_value=1.0, value=100.0, step=1.0
    )
with col2:
    expiry = st.slider("Time to Expiry (years)", 0.05, 3.0, 1.0, 0.05)
    sigma = st.slider("Volatility (σ, %)", 1, 100, 20) / 100
with col3:
    rate = st.slider("Risk-free Rate (r, %)", 0.0, 10.0, 5.0, 0.25) / 100
    dividend = st.slider("Dividend Yield (q, %)", 0.0, 10.0, 0.0, 0.25) / 100

call_col, put_col = st.columns(2)
columns_by_type: tuple[tuple[DeltaGenerator, OptionType], ...] = (
    (call_col, "call"),
    (put_col, "put"),
)
for column, option_type in columns_by_type:
    price = black_scholes_price(
        spot, strike, expiry, rate, sigma, dividend, option_type=option_type
    )
    column.metric(f"European {option_type} price", f"£{price:.2f}")

st.write("The formulae with your values:")
show_substituted_formulae(spot, strike, expiry, rate, sigma, dividend)

st.caption(
    "Black, F. & Scholes, M. (1973). 'The Pricing of Options and Corporate Liabilities.' "
    "Journal of Political Economy, 81(3), 637–654. | "
    "Merton, R.C. (1973). 'Theory of Rational Option Pricing.' "
    "Bell Journal of Economics and Management Science, 4(1), 141–183."
)
