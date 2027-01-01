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
from scipy.stats import norm

from quant_finance.pricing.black_scholes import (
    OptionType,
    black_scholes_d1_d2,
    black_scholes_delta,
    black_scholes_gamma,
    black_scholes_price,
    black_scholes_theta,
)
from quant_finance.pricing.black_scholes_latex import d1_latex, d2_latex, density_latex

st.set_page_config(page_title="The Greeks - Theta", page_icon="📊", layout="wide")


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


def show_derivation(inputs: OptionInputs, option_type: OptionType) -> None:
    """Differentiate the price with respect to time, and rearrange the PDE."""
    spot, _, _, rate, sigma, dividend = inputs.args
    value = black_scholes_price(*inputs.args, option_type=option_type)
    delta = black_scholes_delta(*inputs.args, option_type=option_type)
    gamma = black_scholes_gamma(*inputs.args)
    interest = rate * value
    hedge = (rate - dividend) * spot * delta
    curvature = 0.5 * sigma**2 * spot**2 * gamma
    theta = black_scholes_theta(*inputs.args, option_type=option_type)

    st.markdown("#### From the Black-Scholes formula")
    st.markdown(
        r"Time passing shortens the time to expiry, so $\Theta = -\partial V / \partial T$. "
        "For a call:"
    )
    st.latex(
        r"\frac{\partial C}{\partial T} = -q S e^{-qT} N(d_1) + r K e^{-rT} N(d_2) "
        r"+ S e^{-qT} N'(d_1) \frac{\partial d_1}{\partial T} "
        r"- K e^{-rT} N'(d_2) \frac{\partial d_2}{\partial T}"
    )
    show_identity(inputs)
    st.markdown("This time the derivatives of $d_1$ and $d_2$ differ:")
    st.latex(
        r"\frac{\partial d_1}{\partial T} - \frac{\partial d_2}{\partial T} "
        r"= \frac{\sigma}{2 \sqrt{T}}"
    )
    st.markdown("Putting these together and changing the sign gives the call theta:")
    st.latex(
        r"\Theta_{\text{call}} = -\frac{S e^{-qT} N'(d_1) \sigma}{2 \sqrt{T}} "
        r"+ q S e^{-qT} N(d_1) - r K e^{-rT} N(d_2)"
    )
    st.markdown("Differentiating put-call parity in the same way gives the put.")

    st.markdown("##### Theta in the Black-Scholes PDE")
    st.markdown("Rearranged for theta, the PDE says where time decay comes from:")
    st.latex(r"\Theta = r V - (r - q) S \Delta - \frac{1}{2} \sigma^2 S^2 \Gamma")
    st.latex(rf"{theta:.3f} = {interest:.3f} - ({hedge:.3f}) - {curvature:.3f}")
    st.markdown(
        "The last term is the price of gamma: an option that gains from movement in "
        "either direction loses value when time passes without it. A large gamma "
        "therefore usually comes with a large negative theta."
    )


st.header("The Greeks - Theta")
show_terms()


st.markdown("#### Theta")

st.write(
    "Theta measures how an option's value changes as time passes, with everything else fixed. "
    "It is minus the partial derivative of the option price with respect to the time to expiry."
)
st.write(
    "Theta is quoted per year or per calendar day, the yearly figure divided by 365. For example, "
    "with the default inputs the call theta is about -6.41 per year, or -0.018 per day: it loses about 1.8p overnight."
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

option_type = option_type_radio()
inputs = option_inputs()
spot, strike, expiry, rate, sigma, dividend = inputs.args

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

show_derivation(inputs, option_type)

st.caption(
    "Hull, J.C. (2022). 'Options, Futures, and Other Derivatives', 11th ed. Pearson."
)
show_chain_links("pages/04_greeks_theta.py")
