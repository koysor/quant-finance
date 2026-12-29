import matplotlib.pyplot as plt
import numpy as np
import streamlit as st
from scipy.stats import norm

from quant_finance.pricing.black_scholes import (
    OptionType,
    black_scholes_d1_d2,
    black_scholes_theta,
)
from quant_finance.pricing.black_scholes_latex import d1_latex, d2_latex, density_latex

st.set_page_config(page_title="The Greeks - Theta", page_icon="📊", layout="wide")

OPTION_TYPES: tuple[OptionType, ...] = ("call", "put")


def show_substituted_formulae(
    spot: float,
    strike: float,
    expiry: float,
    rate: float,
    sigma: float,
    dividend: float,
    option_type: OptionType,
) -> None:
    """Show the formulae with the example's values substituted in."""
    args = (spot, strike, expiry, rate, sigma, dividend)
    d1, d2 = black_scholes_d1_d2(*args)
    density = norm.pdf(d1)
    theta = black_scholes_theta(*args, option_type=option_type)
    phi = 1 if option_type == "call" else -1
    operator = "+" if option_type == "call" else "-"

    st.latex(d1_latex(*args))
    st.latex(d2_latex(*args))
    st.latex(density_latex(float(d1)))
    # Split over lines so that the equation fits the page
    st.latex(
        rf"""
        \begin{{aligned}}
        \Theta = {{}} & -\frac{{{spot:.2f} \, e^{{-{dividend:.4f} \times {expiry:.2f}}}
            \times {density:.4f} \times {sigma:.2f}}}{{2 \sqrt{{{expiry:.2f}}}}} \\
        & {operator} \Big( {dividend:.4f} \times {spot:.2f} \,
            e^{{-{dividend:.4f} \times {expiry:.2f}}} \, N({phi * d1:.4f}) \\
        & \qquad - {rate:.4f} \times {strike:.2f} \,
            e^{{-{rate:.4f} \times {expiry:.2f}}} \, N({phi * d2:.4f}) \Big) \\
        = {{}} & {theta:.3f}
        \end{{aligned}}
        """
    )
    st.latex(
        rf"\text{{Per calendar day}} = \frac{{{theta:.3f}}}{{365}} = {theta / 365:.4f}"
    )
    st.caption(
        "Rates and volatility are shown as decimals. Results are calculated from "
        "unrounded values, so working from the rounded figures can differ slightly."
    )


st.header("The Greeks - Theta")


st.markdown("#### Theta")

st.write(
    "Theta measures how an option's value changes as time passes, with everything else fixed. "
    "It is minus the partial derivative of the option price with respect to the time to expiry."
)
st.write(
    "Theta is quoted per year or per calendar day, the yearly figure divided by 365. For example, "
    "a theta of -7.3 per year is -0.02 per day: the option loses about 2p overnight."
)
st.write(
    "Theta is usually negative for an option you hold, because less time is left for the stock to "
    "move in your favour. It can be positive, for example for a deep in-the-money European put, "
    "whose holder is waiting to receive the strike."
)

with st.expander(label="Theta", expanded=True):
    latex_code = r"""
        \Theta = \frac{\partial V}{\partial t} = -\frac{\partial V}{\partial T} \\ \\
        \text{where:} \\
        V = \text{option price} \\
        t = \text{time} \\
        T = \text{time to expiry in years}
        """
    st.code(latex_code, language="latex")
    st.latex(latex_code)

with st.expander(label="Black-Scholes Theta", expanded=False):
    latex_bs = r"""
        \Theta = -\frac{S e^{-qT} N'(d_1) \sigma}{2 \sqrt{T}}
        + \phi \left( q S e^{-qT} N(\phi d_1) - r K e^{-rT} N(\phi d_2) \right) \\ \\
        \phi = 1 \text{ for a call, } -1 \text{ for a put}
        """
    st.code(latex_bs, language="latex")
    st.latex(latex_bs)


st.markdown("#### Interactive Example")

option_type = st.radio("Option Type", OPTION_TYPES, horizontal=True)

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

spots = np.linspace(0.5 * strike, 1.5 * strike, 300)

fig, ax = plt.subplots(figsize=(10, 5))
for fraction in (1.0, 0.25, 1 / 12):
    time = expiry * fraction
    values = black_scholes_theta(
        spots, strike, time, rate, sigma, dividend, option_type=option_type
    )
    ax.plot(spots, values / 365, label=f"T = {time:.2f} years")
ax.axhline(0, color="black", linewidth=0.5)
ax.axvline(spot, color="grey", linestyle="--", linewidth=1, label=f"S = {spot:.0f}")
ax.set_xlabel("Stock Price (S)")
ax.set_ylabel("Theta per calendar day")
ax.set_title(f"Black-Scholes Theta of a European {option_type}")
ax.legend()
ax.grid(True, alpha=0.3)

chart_col, metric_col = st.columns([3, 1])
with chart_col:
    st.pyplot(fig)
    plt.close(fig)
with metric_col:
    value = black_scholes_theta(
        spot, strike, expiry, rate, sigma, dividend, option_type=option_type
    )
    st.metric("Theta per year", f"{value:.3f}")
    st.metric("Theta per calendar day", f"{value / 365:.4f}")

st.write("The formulae with your values:")
show_substituted_formulae(spot, strike, expiry, rate, sigma, dividend, option_type)

st.write("Near the money, time decay speeds up as expiry approaches.")

st.caption(
    "Hull, J.C. (2022). 'Options, Futures, and Other Derivatives', 11th ed. Pearson."
)
