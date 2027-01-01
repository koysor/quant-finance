import matplotlib.pyplot as plt
import numpy as np
import streamlit as st
from option_pages import (
    OPTION_TYPES,
    OptionInputs,
    option_inputs,
    show_chain_links,
    show_identity,
    show_terms,
)

from quant_finance.pricing.black_scholes import (
    black_scholes_d1_d2,
    black_scholes_delta,
)
from quant_finance.pricing.black_scholes_latex import d1_latex

st.set_page_config(page_title="The Greeks - Delta", page_icon="📊", layout="wide")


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
    call = black_scholes_delta(*args, option_type="call")
    put = black_scholes_delta(*args, option_type="put")
    discount = rf"e^{{-{dividend:.4f} \times {expiry:.2f}}}"

    st.latex(d1_latex(*args))
    st.latex(rf"\Delta_{{\text{{call}}}} = {discount} \, N({d1:.4f}) = {call:.4f}")
    st.latex(rf"\Delta_{{\text{{put}}}} = -{discount} \, N({-d1:.4f}) = {put:.4f}")
    st.caption(
        "Rates and volatility are shown as decimals. Results are calculated from "
        "unrounded values, so working from the rounded figures can differ slightly."
    )


def show_derivation(inputs: OptionInputs) -> None:
    """Differentiate the pricing formulae with respect to the stock price."""
    st.markdown("#### From the Black-Scholes formula")
    st.markdown("Start from the price of a call and differentiate with respect to $S$:")
    st.latex(r"C = S e^{-qT} N(d_1) - K e^{-rT} N(d_2)")
    st.latex(
        r"\frac{\partial C}{\partial S} = e^{-qT} N(d_1) "
        r"+ S e^{-qT} N'(d_1) \frac{\partial d_1}{\partial S} "
        r"- K e^{-rT} N'(d_2) \frac{\partial d_2}{\partial S}"
    )
    show_identity(inputs)
    st.markdown(
        r"Also $d_2 = d_1 - \sigma \sqrt{T}$, so "
        r"$\frac{\partial d_1}{\partial S} = \frac{\partial d_2}{\partial S}$. The last "
        "two terms cancel, leaving:"
    )
    st.latex(r"\Delta_{\text{call}} = e^{-qT} N(d_1)")
    st.markdown(
        "For a put there is no need to start again. Differentiate put-call parity:"
    )
    st.latex(
        r"C - P = S e^{-qT} - K e^{-rT} \quad \Rightarrow \quad "
        r"\Delta_{\text{put}} = \Delta_{\text{call}} - e^{-qT}"
    )
    st.markdown(
        r"In the Black-Scholes PDE, delta appears as $(r - q) S \Delta$: the cost of "
        "holding the shares that hedge the option."
    )


st.header("The Greeks - Delta")
show_terms()


st.markdown("#### Delta")

st.write(
    "The delta of an option is the rate of change of the option price, V, with respect to the price of the "
    "underlying asset, S. It is the first partial derivative of the option price with respect to S: "
    "the sensitivity of the option price to small changes in the underlying stock price."
)

with st.expander(label="Delta", expanded=True):
    latex_code = r"""
        \Delta = \frac{\partial V}{\partial S} \\ \\
        \text{where:} \\
        V = \text{option price} \\
        S = \text{price of the underlying asset}
        """
    st.code(latex_code, language="latex")
    st.latex(latex_code)

with st.expander(label="Black-Scholes Delta", expanded=False):
    latex_bs = r"""
        \Delta_{\text{call}} = e^{-qT} N(d_1) \\ \\
        \Delta_{\text{put}} = -e^{-qT} N(-d_1) = \Delta_{\text{call}} - e^{-qT} \\ \\
        d_1 = \frac{\ln(S / K) + (r - q + \sigma^2 / 2) T}{\sigma \sqrt{T}}
        """
    st.code(latex_bs, language="latex")
    st.latex(latex_bs)
    st.write(
        "A call's delta lies between 0 and 1 and a put's between −1 and 0 (between 0 and "
        "$e^{-qT}$ in size when the stock pays a dividend yield $q$)."
    )


st.markdown("#### Interactive Example")

inputs = option_inputs()
spot, strike, expiry, rate, sigma, dividend = inputs.args

spots = np.linspace(0.5 * strike, 1.5 * strike, 300)
args = (strike, expiry, rate, sigma, dividend)
call_delta = black_scholes_delta(spot, *args, option_type="call")
put_delta = black_scholes_delta(spot, *args, option_type="put")

fig, ax = plt.subplots(figsize=(10, 5))
for fraction, colour in zip((1.0, 0.25, 1 / 12), ("C0", "C1", "C2"), strict=True):
    time = expiry * fraction
    for option_type, style in zip(OPTION_TYPES, ("-", "--"), strict=True):
        values = black_scholes_delta(
            spots, strike, time, rate, sigma, dividend, option_type=option_type
        )
        label = f"{option_type.title()}, T = {time:.2f} years"
        ax.plot(spots, values, style, color=colour, label=label)
ax.axvline(spot, color="grey", linestyle="--", linewidth=1, label=f"S = {spot:.0f}")
ax.axhline(0, color="black", linewidth=0.5)
ax.set_xlabel("Stock Price (S)")
ax.set_ylabel("Delta")
ax.set_title("Black-Scholes Delta against the Stock Price")
ax.legend()
ax.grid(True, alpha=0.3)

chart_col, metric_col = st.columns([3, 1])
with chart_col:
    st.pyplot(fig)
    plt.close(fig)
with metric_col:
    st.metric("Call Delta", f"{call_delta:.4f}")
    st.metric("Put Delta", f"{put_delta:.4f}")

st.write("The formulae with your values:")
show_substituted_formulae(spot, strike, expiry, rate, sigma, dividend)

st.write(
    "Delta moves towards 1 (call) or −1 (put) as the option moves into the money, and towards 0 "
    "as it moves out of the money. The shorter the time to expiry, the steeper the change around the strike."
)


st.markdown("#### Option Delta and Hedging")

st.write(
    f"With these inputs the call delta is {call_delta:.2f}, so the call price changes by approximately "
    f"£{call_delta:.2f} for a £1.00 change in the stock price. To hedge a short call position, an investor "
    "buys delta shares of stock for each option sold."
)

st.write(
    "**Delta-neutral** means that the position has no exposure to small moves in the stock."
)

st.write(
    f"E.g., if an investor is short 1,000 of these call options, they need to be long "
    f"{1000 * call_delta:,.0f} (${call_delta:.2f} \\cdot 1000$) shares of the underlying."
)

st.write(
    "The delta changes as the stock price and time change, so to keep a position **delta-neutral** the "
    "number of shares held must be adjusted continually by buying and selling the stock. This is known as "
    "**rebalancing** or **dynamic hedging**."
)

show_derivation(inputs)

st.caption(
    "Hull, J.C. (2022). 'Options, Futures, and Other Derivatives', 11th ed. Pearson."
)
show_chain_links("pages/02_greeks_delta.py")
