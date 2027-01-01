import streamlit as st
from option_pages import (
    OPTION_TYPES,
    OptionInputs,
    option_inputs,
    show_chain_links,
    show_terms,
)
from streamlit.delta_generator import DeltaGenerator

from quant_finance.pricing.black_scholes import (
    OptionType,
    black_scholes_d1_d2,
    black_scholes_delta,
    black_scholes_gamma,
    black_scholes_price,
    black_scholes_rho,
    black_scholes_theta,
    black_scholes_vega,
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


def show_greeks(inputs: OptionInputs) -> None:
    """Tabulate the five Greeks of the call and the put."""
    columns: dict[str, list[str]] = {
        "Greek": ["Delta Δ", "Gamma Γ", "Theta Θ", "Vega", "Rho ρ"],
        "Change in price per unit change in": [
            "stock price",
            "stock price, twice (change in delta)",
            "time, in years",
            "volatility",
            "interest rate",
        ],
    }
    for option_type in OPTION_TYPES:
        delta = black_scholes_delta(*inputs.args, option_type=option_type)
        gamma = black_scholes_gamma(*inputs.args)
        theta = black_scholes_theta(*inputs.args, option_type=option_type)
        vega = black_scholes_vega(*inputs.args)
        rho = black_scholes_rho(*inputs.args, option_type=option_type)
        columns[option_type.title()] = [
            f"{delta:.4f}",
            f"{gamma:.5f}",
            f"{theta:.3f}",
            f"{vega:.3f}",
            f"{rho:.3f}",
        ]
    st.table(columns)


def show_pde_check(inputs: OptionInputs) -> None:
    """Add up the four terms of the PDE for the call and the put."""
    spot, _, _, rate, sigma, dividend = inputs.args
    for option_type in OPTION_TYPES:
        value = black_scholes_price(*inputs.args, option_type=option_type)
        theta = black_scholes_theta(*inputs.args, option_type=option_type)
        gamma_term = 0.5 * sigma**2 * spot**2 * black_scholes_gamma(*inputs.args)
        delta_term = (
            (rate - dividend)
            * spot
            * black_scholes_delta(*inputs.args, option_type=option_type)
        )
        interest_term = -rate * value
        # Adding 0.0 stops a rounding error showing as "-0.000"
        total = round(float(theta + gamma_term + delta_term + interest_term), 3) + 0.0
        st.latex(
            rf"\text{{{option_type.title()}:}} \quad {theta:.3f} + {gamma_term:.3f} "
            rf"+ ({delta_term:.3f}) + ({interest_term:.3f}) = {total:.3f}"
        )


st.header("Black-Scholes Model")
show_terms()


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

st.write("For a stock that pays a continuous dividend yield $q$:")

latex_code = r"""
\frac{\partial V}{\partial t} + \frac{1}{2} \sigma^2 S^2 \frac{\partial^2 V}{\partial S^2} + (r - q) S \frac{\partial V}{\partial S} - r V = 0"""
st.code(latex_code, language="latex")
st.latex(latex_code)

st.write("Where:")
st.write("- $V(t,S)$ is the option price as a function of time $t$ and stock price $S$")
st.write(r"- $\sigma$ is the volatility of the underlying stock")
st.write("- $r$ is the risk-free interest rate and $q$ the dividend yield")

st.write(
    "Three of the partial derivatives have names. They are **Greeks**, each measuring how "
    "the option price moves when one thing changes:"
)
st.latex(r"\Theta + \frac{1}{2} \sigma^2 S^2 \Gamma + (r - q) S \Delta - r V = 0")

st.markdown(
    r"""
| Term | Meaning |
|---|---|
| $\Theta = \frac{\partial V}{\partial t}$ (theta) | **Time decay**: how the value changes as time passes, with the stock price fixed. Usually negative for an option you hold. |
| $\frac{1}{2} \sigma^2 S^2 \Gamma$ (gamma) | What **curvature** is worth: a hedged holder gains from moves in either direction, and more so the larger $\sigma$ is. |
| $(r - q) S \Delta$ (delta) | The **cost of the hedge**: interest on the $\Delta$ shares held against the option, less their dividends. The stock's expected return does not appear. |
| $- r V$ | The **interest** that the money tied up in the option could have earned. |
"""
)

st.write(
    "The four terms sum to zero for any option on this stock, whatever its payoff: this is "
    "what a fair, no-arbitrage price means. The payoff at expiry is what picks out the call "
    "or the put."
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

st.write("$N$ is the standard normal cumulative distribution function.")

st.markdown("##### What $d_1$ and $d_2$ mean")
st.markdown(
    r"""
Both measure how far in the money the option is likely to finish, counted in standard deviations.
They are worked out in the **risk-neutral** world, a pricing device in which the stock is expected
to grow at $r - q$, whatever investors really expect.

- **$d_2$**: in that world $\ln S_T$ is normally distributed with mean $\ln S + (r - q - \frac{1}{2}\sigma^2) T$
  and standard deviation $\sigma \sqrt{T}$. $d_2$ is the number of standard deviations by which the mean
  lies above $\ln K$, so **$N(d_2)$ is the risk-neutral probability that a call finishes in the money**.
- **$d_1$**: the same distance with each outcome weighted by the stock price at expiry, which raises the
  mean by $\sigma^2 T$. A call holder receives the share only when $S_T > K$, which is when it is worth
  more. So $S e^{-qT} N(d_1)$ is **today's value of receiving the share if the call finishes in the money**,
  and $e^{-qT} N(d_1)$ is the call's delta.

The call price is that value less $K e^{-rT} N(d_2)$, today's value of paying the strike in the same cases.
"""
)

st.markdown("#### Calculator")

inputs = option_inputs()
spot, strike, expiry, rate, sigma, dividend = inputs.args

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

st.markdown("#### The Greeks of this option")

st.write(
    "Differentiating the pricing formulae gives the Greeks. Here they are for the option in "
    "the calculator, in the order the next pages take them."
)
show_greeks(inputs)

st.write("Put into the PDE, the values for each option sum to zero:")
show_pde_check(inputs)

st.write(
    "**Vega** and **rho** are not in the PDE, because it treats $\\sigma$ and $r$ as "
    "constants. They ask a different question: how would the price change if we had chosen "
    "another value? That matters because neither is constant in real markets, and "
    "$\\sigma$ cannot be observed at all."
)

st.caption(
    "Black, F. & Scholes, M. (1973). 'The Pricing of Options and Corporate Liabilities.' "
    "Journal of Political Economy, 81(3), 637–654. | "
    "Merton, R.C. (1973). 'Theory of Rational Option Pricing.' "
    "Bell Journal of Economics and Management Science, 4(1), 141–183."
)
show_chain_links("pages/01_black_scholes.py")
