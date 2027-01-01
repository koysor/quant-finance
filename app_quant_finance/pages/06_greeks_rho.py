import matplotlib.pyplot as plt
import numpy as np
import streamlit as st
from option_pages import (
    OptionInputs,
    option_inputs,
    option_type_radio,
    show_chain_links,
    show_identity,
    show_terms,
)

from quant_finance.pricing.black_scholes import (
    OptionType,
    black_scholes_d1_d2,
    black_scholes_delta,
    black_scholes_price,
    black_scholes_rho,
)
from quant_finance.pricing.black_scholes_latex import d1_latex, d2_latex

st.set_page_config(page_title="The Greeks - Rho", page_icon="📊", layout="wide")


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
    _, d2 = black_scholes_d1_d2(*args)
    rho = black_scholes_rho(*args, option_type=option_type)
    phi = 1 if option_type == "call" else -1
    minus = "" if option_type == "call" else "-"

    st.latex(d1_latex(*args))
    st.latex(d2_latex(*args))
    st.latex(
        rf"\rho = {minus}{strike:.2f} \times {expiry:.2f} \times "
        rf"e^{{-{rate:.4f} \times {expiry:.2f}}} \, N({phi * d2:.4f}) = {rho:.3f}"
    )
    st.latex(
        rf"\text{{Per percentage point}} = \frac{{{rho:.3f}}}{{100}} = {rho / 100:.4f}"
    )
    st.caption(
        "Rates and volatility are shown as decimals. Results are calculated from "
        "unrounded values, so working from the rounded figures can differ slightly."
    )


def show_derivation(inputs: OptionInputs, option_type: OptionType) -> None:
    """Differentiate the price with respect to the rate, and link to delta."""
    spot, _, expiry, _, _, _ = inputs.args
    value = black_scholes_price(*inputs.args, option_type=option_type)
    delta = black_scholes_delta(*inputs.args, option_type=option_type)
    from_delta = expiry * (spot * delta - value)

    st.markdown("#### From the Black-Scholes formula")
    st.markdown(
        "The rate discounts the strike, and also appears in $d_1$ and $d_2$. For a call:"
    )
    st.latex(
        r"\frac{\partial C}{\partial r} = T K e^{-rT} N(d_2) "
        r"+ S e^{-qT} N'(d_1) \frac{\partial d_1}{\partial r} "
        r"- K e^{-rT} N'(d_2) \frac{\partial d_2}{\partial r}"
    )
    show_identity(inputs)
    st.markdown(
        r"Both derivatives equal $\sqrt{T} / \sigma$, so the last two terms cancel:"
    )
    st.latex(r"\rho_{\text{call}} = K T e^{-rT} N(d_2)")
    st.markdown("Put-call parity, differentiated with respect to $r$, gives the put:")
    st.latex(r"\rho_{\text{put}} = \rho_{\text{call}} - K T e^{-rT}")

    st.markdown("##### Rho and the Black-Scholes PDE")
    st.markdown(
        r"Like vega, rho is **not** a term in the PDE, which treats $r$ as a constant. It "
        "can be written using delta:"
    )
    st.latex(r"\rho = T \left( S \Delta - V \right)")
    st.markdown(
        r"$S \Delta - V$ is the cash borrowed (or, if negative, lent) to copy the option "
        f"with shares. A higher rate changes the cost of that loan. With your values "
        f"$T (S \\Delta - V)$ = {from_delta:.3f}."
    )


st.header("The Greeks - Rho")
show_terms()


st.markdown("#### Rho")

st.write(
    "Rho measures the sensitivity of an option's price to changes in the risk-free interest rate. "
    "It is the partial derivative of the option price with respect to that rate."
)
st.write(
    "Rho is quoted per unit of rate (a rise of 1.00, or 100 percentage points) or per percentage "
    "point, that figure divided by 100. For example, with the default inputs the call rho is about 53 per unit, or 0.53 per point: a "
    "rise in the rate from 5% to 6% adds about 53p to the option price."
)
st.write(
    "A higher rate lowers the present value of the strike. That helps the holder of a call, who "
    "pays the strike, and hurts the holder of a put, who receives it. So rho is positive for calls "
    "and negative for puts."
)

with st.expander(label="Rho", expanded=True):
    latex_code = r"""
        \rho = \frac{\partial V}{\partial r} \\ \\
        \text{where:} \\
        V = \text{option price} \\
        r = \text{risk-free interest rate}
        """
    st.code(latex_code, language="latex")
    st.latex(latex_code)

with st.expander(label="Black-Scholes Rho", expanded=False):
    latex_bs = r"""
        \rho = \phi K T e^{-rT} N(\phi d_2) \\ \\
        \phi = 1 \text{ for a call, } -1 \text{ for a put}
        """
    st.code(latex_bs, language="latex")
    st.latex(latex_bs)


st.markdown("#### Interactive Example")

option_type = option_type_radio()
inputs = option_inputs()
spot, strike, expiry, rate, sigma, dividend = inputs.args

spots = np.linspace(0.5 * strike, 1.5 * strike, 300)

fig, ax = plt.subplots(figsize=(10, 5))
for fraction in (1.0, 0.25, 1 / 12):
    time = expiry * fraction
    values = black_scholes_rho(
        spots, strike, time, rate, sigma, dividend, option_type=option_type
    )
    ax.plot(spots, values / 100, label=f"T = {time:.2f} years")
ax.axhline(0, color="black", linewidth=0.5)
ax.axvline(spot, color="grey", linestyle="--", linewidth=1, label=f"S = {spot:.0f}")
ax.set_xlabel("Stock Price (S)")
ax.set_ylabel("Rho per percentage point")
ax.set_title(f"Black-Scholes Rho of a European {option_type}")
ax.legend()
ax.grid(True, alpha=0.3)

chart_col, metric_col = st.columns([3, 1])
with chart_col:
    st.pyplot(fig)
    plt.close(fig)
with metric_col:
    value = black_scholes_rho(
        spot, strike, expiry, rate, sigma, dividend, option_type=option_type
    )
    st.metric("Rho per unit of rate", f"{value:.3f}")
    st.metric("Rho per percentage point", f"{value / 100:.4f}")

st.write("The formulae with your values:")
show_substituted_formulae(spot, strike, expiry, rate, sigma, dividend, option_type)

st.write(
    "Longer-dated options usually have larger rho: the strike is discounted over more time."
)

show_derivation(inputs, option_type)

st.caption(
    "Hull, J.C. (2022). 'Options, Futures, and Other Derivatives', 11th ed. Pearson."
)
show_chain_links("pages/06_greeks_rho.py")
