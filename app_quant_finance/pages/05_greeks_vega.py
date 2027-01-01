import matplotlib.pyplot as plt
import numpy as np
import streamlit as st
from option_pages import (
    OptionInputs,
    option_inputs,
    show_chain_links,
    show_identity,
    show_terms,
)
from scipy.stats import norm

from quant_finance.pricing.black_scholes import (
    black_scholes_d1_d2,
    black_scholes_gamma,
    black_scholes_vega,
)
from quant_finance.pricing.black_scholes_latex import d1_latex, density_latex

st.set_page_config(page_title="The Greeks - Vega", page_icon="📊", layout="wide")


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
    vega = black_scholes_vega(*args)

    st.latex(d1_latex(*args))
    st.latex(density_latex(float(d1)))
    st.latex(
        rf"\mathcal{{V}} = {spot:.2f} \, e^{{-{dividend:.4f} \times {expiry:.2f}}} "
        rf"\times {density:.4f} \times \sqrt{{{expiry:.2f}}} = {vega:.3f}"
    )
    st.latex(rf"\text{{Per vol point}} = \frac{{{vega:.3f}}}{{100}} = {vega / 100:.4f}")
    st.caption(
        "Rates and volatility are shown as decimals. Results are calculated from "
        "unrounded values, so working from the rounded figures can differ slightly."
    )


def show_derivation(inputs: OptionInputs) -> None:
    """Differentiate the price with respect to volatility, and link to gamma."""
    spot, _, expiry, _, sigma, _ = inputs.args
    from_gamma = sigma * expiry * spot**2 * black_scholes_gamma(*inputs.args)

    st.markdown("#### From the Black-Scholes formula")
    st.markdown(r"Volatility appears in the call price only through $d_1$ and $d_2$:")
    st.latex(
        r"\frac{\partial C}{\partial \sigma} "
        r"= S e^{-qT} N'(d_1) \frac{\partial d_1}{\partial \sigma} "
        r"- K e^{-rT} N'(d_2) \frac{\partial d_2}{\partial \sigma}"
    )
    show_identity(inputs)
    st.markdown(
        r"Since $d_1 - d_2 = \sigma \sqrt{T}$, the two derivatives differ by "
        r"$\sqrt{T}$, which gives:"
    )
    st.latex(r"\mathcal{V} = S e^{-qT} N'(d_1) \sqrt{T}")
    st.markdown("Put-call parity has no $\\sigma$ in it, so a put has the same vega.")

    st.markdown("##### Vega and the Black-Scholes PDE")
    st.markdown(
        r"Vega is **not** a term in the PDE, which treats $\sigma$ as a constant. It is "
        "still tied to a term that is, because comparing the formulae gives:"
    )
    st.latex(r"\mathcal{V} = \sigma T S^2 \Gamma")
    st.caption(f"With your values, $\\sigma T S^2 \\Gamma$ = {from_gamma:.3f}.")
    st.markdown(
        "So for European options of one expiry, more gamma means more vega. Traders "
        "watch vega because the market's volatility changes, although the model says it "
        "cannot."
    )


st.header("The Greeks - Vega")
show_terms()


st.markdown("#### Vega")

st.write(
    "Vega measures the sensitivity of an option's price to changes in the volatility of the underlying asset. "
    "It is the partial derivative of the option price with respect to volatility."
)
st.write(
    "Vega is quoted in two ways, so always check the convention. Per unit of volatility it is the change in "
    "price if volatility rose by 1.00 (100 vol points); per vol point (one percentage point of volatility) it is that figure divided by 100. For "
    "example, with the default inputs vega is about 37.5 per unit of volatility, or 0.375 per vol point: a rise "
    "in volatility from 20% to 21% increases the option price by about 0.38."
)
st.write(
    "For a given underlying price, strike, expiry and risk-free rate, the vega of a European call equals the "
    "vega of a European put."
)
st.write(
    "Higher volatility increases the value of both calls and puts, so vega is positive for long options and "
    "negative for short options. Vega is highest for at-the-money options, falls as the option moves further "
    "in or out of the money, and rises with the time to expiry."
)

with st.expander(label="Vega", expanded=True):
    latex_code = r"""
        \mathcal{V} = \frac{\partial V}{\partial \sigma} \\ \\
        \text{where:} \\
        V = \text{option price} \\
        \sigma = \text{volatility of the underlying asset}
        """
    st.code(latex_code, language="latex")
    st.latex(latex_code)

with st.expander(label="Black-Scholes Vega", expanded=False):
    latex_bs = r"""
        \mathcal{V} = S e^{-qT} N'(d_1) \sqrt{T} \\ \\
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
        black_scholes_vega(spots, strike, time, rate, sigma, dividend) / 100,
        label=f"T = {time:.2f} years",
    )
ax.axvline(spot, color="grey", linestyle="--", linewidth=1, label=f"S = {spot:.0f}")
ax.set_xlabel("Stock Price (S)")
ax.set_ylabel("Vega per vol point")
ax.set_title("Black-Scholes Vega against the Stock Price")
ax.legend()
ax.grid(True, alpha=0.3)

chart_col, metric_col = st.columns([3, 1])
with chart_col:
    st.pyplot(fig)
    plt.close(fig)
with metric_col:
    vega = black_scholes_vega(spot, strike, expiry, rate, sigma, dividend)
    st.metric("Vega per unit of volatility", f"{vega:.3f}")
    st.metric("Vega per vol point", f"{vega / 100:.4f}")
    st.caption(
        f"A rise in volatility from {sigma:.0%} to {sigma + 0.01:.0%} increases the call "
        f"or put price by about £{vega / 100:.3f}."
    )

st.write("The formulae with your values:")
show_substituted_formulae(spot, strike, expiry, rate, sigma, dividend)

st.write(
    "Longer-dated options have more vega: there is more time for volatility to affect where the stock ends up."
)

show_derivation(inputs)

st.caption(
    "Hull, J.C. (2022). 'Options, Futures, and Other Derivatives', 11th ed. Pearson."
)
show_chain_links("pages/05_greeks_vega.py")
