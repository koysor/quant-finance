"""What the Black-Scholes page and the five Greek pages share.

The pages are read in order and follow one option through, so the inputs,
the previous and next links and the identity every derivation uses live here.
"""

from dataclasses import astuple, dataclass

import numpy as np
import streamlit as st
from scipy.stats import norm
from streamlit.errors import StreamlitPageNotFoundError

from quant_finance.pricing.black_scholes import OptionType, black_scholes_d1_d2

OPTION_TYPES: tuple[OptionType, ...] = ("call", "put")

# The reading order: the three Greeks in the PDE, then the two that are not
CHAIN: tuple[tuple[str, str], ...] = (
    ("pages/01_black_scholes.py", "Black-Scholes"),
    ("pages/02_greeks_delta.py", "Delta"),
    ("pages/03_greeks_gamma.py", "Gamma"),
    ("pages/04_greeks_theta.py", "Theta"),
    ("pages/05_greeks_vega.py", "Vega"),
    ("pages/06_greeks_rho.py", "Rho"),
)


@dataclass(frozen=True)
class OptionInputs:
    """The option being studied, with rates and volatility as decimals."""

    spot: float
    strike: float
    expiry: float
    rate: float
    sigma: float
    dividend: float

    @property
    def args(self) -> tuple[float, float, float, float, float, float]:
        """The values in the order the Black-Scholes functions take them."""
        return astuple(self)


def _remember(name: str) -> None:
    """Keep a widget's value where it survives a change of page."""
    st.session_state[f"option_{name}"] = st.session_state[f"widget_{name}"]


def _widget_key[T](name: str, default: T) -> str:
    """Give a widget the value last chosen on any page, and return its key."""
    # Streamlit forgets a widget's state when its page is not shown, so the
    # value is also kept under a key that no widget owns
    st.session_state.setdefault(f"option_{name}", default)
    st.session_state[f"widget_{name}"] = st.session_state[f"option_{name}"]
    return f"widget_{name}"


def option_inputs() -> OptionInputs:
    """Draw the six inputs, carrying their values from page to page."""
    col1, col2, col3 = st.columns(3)
    with col1:
        strike = st.number_input(
            "Strike Price (K)",
            min_value=1.0,
            step=1.0,
            key=_widget_key("strike", 100.0),
            on_change=_remember,
            args=("strike",),
        )
        spot = st.number_input(
            "Current Stock Price (S)",
            min_value=1.0,
            step=1.0,
            key=_widget_key("spot", 100.0),
            on_change=_remember,
            args=("spot",),
        )
    with col2:
        expiry = st.slider(
            "Time to Expiry (years)",
            0.05,
            3.0,
            step=0.05,
            key=_widget_key("expiry", 1.0),
            on_change=_remember,
            args=("expiry",),
        )
        sigma = st.slider(
            "Volatility (σ, %)",
            1,
            100,
            key=_widget_key("sigma", 20),
            on_change=_remember,
            args=("sigma",),
        )
    with col3:
        rate = st.slider(
            "Risk-free Rate (r, %)",
            0.0,
            10.0,
            step=0.25,
            key=_widget_key("rate", 5.0),
            on_change=_remember,
            args=("rate",),
        )
        dividend = st.slider(
            "Dividend Yield (q, %)",
            0.0,
            10.0,
            step=0.25,
            key=_widget_key("dividend", 0.0),
            on_change=_remember,
            args=("dividend",),
        )
    return OptionInputs(spot, strike, expiry, rate / 100, sigma / 100, dividend / 100)


def option_type_radio() -> OptionType:
    """Choose a call or a put, carrying the choice from page to page."""
    return st.radio(
        "Option Type",
        OPTION_TYPES,
        horizontal=True,
        key=_widget_key("type", OPTION_TYPES[0]),
        on_change=_remember,
        args=("type",),
    )


def show_terms() -> None:
    """Explain the terms and symbols that these six pages use."""
    with st.expander("Terms and symbols used on these pages"):
        st.markdown(
            r"""
**The contract**

- **Call / put**: the right, but not the obligation, to buy (call) or sell (put) a share at a fixed price
- **Strike** $K$: that fixed price
- **Expiry**: when the right ends; a **European** option can be used only then
- **Payoff**: what the option is worth at expiry, $\max(S_T - K, 0)$ for a call and $\max(K - S_T, 0)$ for a put
- **In / at / out of the money**: using the option now would pay something / the stock price is at the strike / it would pay nothing
- **Long / short**: you have bought the option or share / you have sold it, possibly without owning it first

**The inputs**

- $S$: the stock price today; $S_T$ is the price at expiry
- $T$: the time to expiry in years
- $\sigma$, **volatility**: how much the stock price varies, as a yearly standard deviation of its returns
- $r$, **risk-free rate**: the interest earned with no risk of loss
- $q$, **dividend yield**: the yearly dividends as a fraction of the stock price

**The maths**

- $N(x)$: the probability that a standard normal variable (mean 0, variance 1) is below $x$
- $N'(x)$: the height of the normal bell curve at $x$, the slope of $N$
- $d_1, d_2$: measures of how far in the money the option is likely to finish, in standard deviations; see the Black-Scholes page
- **Partial derivative** $\frac{\partial V}{\partial S}$: how fast $V$ changes with $S$ when everything else is held fixed

**Markets**

- **Present value**: what a later payment is worth today, after discounting at the rate $r$
- **Hedge**: a second position that offsets the risk of the first
- **Arbitrage**: a profit with no cost and no risk
- **Put-call parity**: $C - P = S e^{-qT} - K e^{-rT}$, which links the prices of a European call $C$ and put $P$ with the same strike and expiry
"""
        )


def show_identity(inputs: OptionInputs) -> None:
    """Show the identity that cancels terms when the price is differentiated."""
    d1, d2 = black_scholes_d1_d2(*inputs.args)
    spot_side = (
        inputs.spot * float(norm.pdf(d1)) / _growth(inputs.dividend, inputs.expiry)
    )
    strike_side = (
        inputs.strike * float(norm.pdf(d2)) / _growth(inputs.rate, inputs.expiry)
    )

    st.markdown(
        "$d_1$ and $d_2$ also depend on the inputs, so differentiating gives extra "
        "terms in $N'$. They simplify because of one identity:"
    )
    st.latex(r"S e^{-qT} N'(d_1) = K e^{-rT} N'(d_2)")
    st.caption(
        f"With your values the left side is {spot_side:.4f} and the right side {strike_side:.4f}. It follows from "
        "$d_1^2 - d_2^2 = 2 \\ln(S / K) + 2 (r - q) T$."
    )


def _growth(rate: float, expiry: float) -> float:
    """The growth factor e^(rate * expiry), to divide by when discounting."""
    return float(np.exp(rate * expiry))


def show_chain_links(current: str) -> None:
    """Link to the pages before and after ``current`` in the reading order."""
    position = [path for path, _ in CHAIN].index(current)
    st.divider()
    previous_col, next_col = st.columns(2)
    try:
        if position > 0:
            path, title = CHAIN[position - 1]
            previous_col.page_link(path, label=f"← Previous: {title}")
        if position < len(CHAIN) - 1:
            path, title = CHAIN[position + 1]
            next_col.page_link(path, label=f"Next: {title} →")
    except StreamlitPageNotFoundError:
        # A page run on its own, as the tests do, has no navigation to link into
        pass
