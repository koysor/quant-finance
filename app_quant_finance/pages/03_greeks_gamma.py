import matplotlib.pyplot as plt
import numpy as np
import streamlit as st
from option_pages import OptionInputs, option_inputs, show_chain_links, show_terms
from scipy.stats import norm

from quant_finance.pricing.black_scholes import (
    black_scholes_d1_d2,
    black_scholes_gamma,
)
from quant_finance.pricing.black_scholes_latex import d1_latex, density_latex

st.set_page_config(page_title="The Greeks - Gamma", page_icon="📊", layout="wide")


def show_substituted_formulae(
    spot: float,
    strike: float,
    expiry: float,
    rate: float,
    sigma: float,
    dividend: float,
) -> None:
    """Show the formulae with the example's values substituted in."""
    args = (spot, strike, expiry, rate, sigma, dividend)
    d1, _ = black_scholes_d1_d2(*args)
    density = norm.pdf(d1)
    gamma = black_scholes_gamma(*args)

    st.latex(d1_latex(*args))
    st.latex(density_latex(float(d1)))
    st.latex(
        rf"\Gamma = \frac{{e^{{-{dividend:.4f} \times {expiry:.2f}}} \times {density:.4f}}}"
        rf"{{{spot:.2f} \times {sigma:.2f} \sqrt{{{expiry:.2f}}}}} = {gamma:.5f}"
    )
    st.caption(
        "Rates and volatility are shown as decimals. Results are calculated from "
        "unrounded values, so working from the rounded figures can differ slightly."
    )


def show_derivation(inputs: OptionInputs) -> None:
    """Differentiate delta, and show what gamma contributes to the PDE."""
    spot, _, _, _, sigma, _ = inputs.args
    gamma_term = 0.5 * sigma**2 * spot**2 * black_scholes_gamma(*inputs.args)

    st.markdown("#### From the Black-Scholes formula")
    st.markdown(
        "Differentiate the call delta from the previous page once more. Only $d_1$ "
        "depends on $S$:"
    )
    st.latex(
        r"\Gamma = \frac{\partial}{\partial S} \left( e^{-qT} N(d_1) \right) "
        r"= e^{-qT} N'(d_1) \frac{\partial d_1}{\partial S}, \qquad "
        r"\frac{\partial d_1}{\partial S} = \frac{1}{S \sigma \sqrt{T}}"
    )
    st.markdown(
        r"The put delta differs from the call delta by the constant $e^{-qT}$, which "
        "differentiates to zero, so a put has the same gamma."
    )
    st.markdown(
        r"In the Black-Scholes PDE, gamma appears as $\frac{1}{2} \sigma^2 S^2 \Gamma$, "
        "what the curvature of the option price is worth each year. With your values it "
        f"is {gamma_term:.3f}. The next page shows that theta pays for it."
    )


st.header("The Greeks - Gamma")
show_terms()


st.markdown("#### Gamma")

st.write(
    r"Gamma, $\Gamma$, is the rate of change of an option's delta with respect to the price of the underlying "
    "asset. It is the second partial derivative of the option price with respect to the underlying price, so it "
    "measures the curvature of the option price that delta does not capture."
)
st.write(
    "Gamma is positive for long calls and puts and negative for short ones, and a call and a put with the same "
    "strike and expiry have the same gamma."
)
st.write(
    "Gamma is highest for at-the-money options and falls as the option moves further in or out of the money. "
    "As expiry approaches, the gamma of an at-the-money option rises sharply."
)
st.write(
    "It can be thought of as a measure of how often a position needs to be rebalanced to stay delta-neutral: "
    "the larger the gamma, the faster delta drifts when the stock moves."
)

with st.expander(label="Gamma", expanded=True):
    latex_code = r"""
        \Gamma = \frac{\partial \Delta}{\partial S} = \frac{\partial^2 V}{\partial S^2} \\ \\
        \text{where:} \\
        V = \text{option price} \\
        S = \text{price of the underlying asset} \\
        \Delta = \text{delta of the option}
        """
    st.code(latex_code, language="latex")
    st.latex(latex_code)

with st.expander(label="Black-Scholes Gamma", expanded=False):
    latex_bs = r"""
        \Gamma = \frac{e^{-qT} N'(d_1)}{S \sigma \sqrt{T}} \\ \\
        N'(x) = \frac{1}{\sqrt{2\pi}} e^{-x^2 / 2}
        """
    st.code(latex_bs, language="latex")
    st.latex(latex_bs)


st.markdown("#### Interactive Example")

inputs = option_inputs()
spot, strike, expiry, rate, sigma, dividend = inputs.args

spots = np.linspace(0.5 * strike, 1.5 * strike, 300)

fig, ax = plt.subplots(figsize=(10, 5))
for fraction in (1.0, 0.25, 1 / 12):
    time = expiry * fraction
    ax.plot(
        spots,
        black_scholes_gamma(spots, strike, time, rate, sigma, dividend),
        label=f"T = {time:.2f} years",
    )
ax.axvline(spot, color="grey", linestyle="--", linewidth=1, label=f"S = {spot:.0f}")
ax.set_xlabel("Stock Price (S)")
ax.set_ylabel("Gamma")
ax.set_title("Black-Scholes Gamma against the Stock Price")
ax.legend()
ax.grid(True, alpha=0.3)

chart_col, metric_col = st.columns([3, 1])
with chart_col:
    st.pyplot(fig)
    plt.close(fig)
with metric_col:
    gamma = black_scholes_gamma(spot, strike, expiry, rate, sigma, dividend)
    st.metric("Gamma (call or put)", f"{gamma:.5f}")
    st.caption(f"A £1 rise in the stock changes delta by about {gamma:.4f}.")

st.write("The formulae with your values:")
show_substituted_formulae(spot, strike, expiry, rate, sigma, dividend)

st.write(
    "The curves show gamma concentrating around the strike as expiry approaches: a short-dated at-the-money "
    "option's delta can swing from near 0 to near 1 over a small move in the stock."
)


st.markdown("#### Gamma Hedging")

st.write(
    "**Delta-neutral** positions are hedged against small changes in the underlying asset price."
)
st.write(
    "**Gamma-neutral** positions are also hedged against larger changes, because delta then stays close to "
    "zero as the stock moves. The stock itself has zero gamma, so gamma can only be changed by trading "
    "options. A gamma hedge therefore has two steps:"
)
st.write(
    "1. Buy or sell options until the gamma of the whole position is zero.\n"
    "2. Those options change the position's delta, so buy or sell the stock to bring delta back to zero."
)

show_derivation(inputs)

st.caption(
    "Hull, J.C. (2022). 'Options, Futures, and Other Derivatives', 11th ed. Pearson."
)
show_chain_links("pages/03_greeks_gamma.py")
