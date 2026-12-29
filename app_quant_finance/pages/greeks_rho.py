import matplotlib.pyplot as plt
import numpy as np
import streamlit as st

from quant_finance.pricing.black_scholes import black_scholes_rho

st.set_page_config(page_title="The Greeks - Rho", page_icon="📊", layout="wide")
st.header("The Greeks - Rho")


st.markdown("#### Rho")

st.write(
    "Rho measures the sensitivity of an option's price to changes in the risk-free interest rate. "
    "It is the partial derivative of the option price with respect to that rate."
)
st.write(
    "Rho is quoted per unit of rate (a rise of 1.00, or 100 percentage points) or per percentage "
    "point, that figure divided by 100. For example, a rho of 53 per unit is 0.53 per point: a "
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

option_type = st.radio("Option Type", ["call", "put"], horizontal=True)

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

st.write(
    "Longer-dated options usually have larger rho: the strike is discounted over more time."
)

st.caption(
    "Hull, J.C. (2022). 'Options, Futures, and Other Derivatives', 11th ed. Pearson."
)
