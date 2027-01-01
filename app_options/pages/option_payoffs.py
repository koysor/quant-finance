from collections.abc import Callable
from dataclasses import dataclass

import matplotlib.pyplot as plt
import numpy as np
import streamlit as st

from quant_finance.options.payoffs import (
    call_break_even,
    long_call_payoff,
    long_put_payoff,
    put_break_even,
    short_call_payoff,
    short_put_payoff,
)

st.set_page_config(page_title="Option Payoffs", page_icon="📈", layout="wide")


@dataclass(frozen=True)
class Position:
    """What differs between the four single-option positions.

    In max_loss and max_profit, {limit} stands for the strike less the premium.
    """

    payoff: Callable[[np.ndarray, float, float], np.ndarray]
    break_even: Callable[[float, float], float]
    formula: str
    max_loss: str
    max_profit: str


POSITIONS = {
    "Long Call": Position(
        payoff=long_call_payoff,
        break_even=call_break_even,
        formula=r"\text{Profit} = \max(S_T - K, 0) - \text{Premium}",
        max_loss="Premium paid (limited)",
        max_profit="Unlimited",
    ),
    "Short Call": Position(
        payoff=short_call_payoff,
        break_even=call_break_even,
        formula=r"\text{Profit} = \text{Premium} - \max(S_T - K, 0)",
        max_loss="Unlimited",
        max_profit="Premium received (limited)",
    ),
    "Long Put": Position(
        payoff=long_put_payoff,
        break_even=put_break_even,
        formula=r"\text{Profit} = \max(K - S_T, 0) - \text{Premium}",
        max_loss="Premium paid (limited)",
        max_profit="£{limit:.2f} (if stock goes to £0)",
    ),
    "Short Put": Position(
        payoff=short_put_payoff,
        break_even=put_break_even,
        formula=r"\text{Profit} = \text{Premium} - \max(K - S_T, 0)",
        max_loss="£{limit:.2f} (if stock goes to £0)",
        max_profit="Premium received (limited)",
    ),
}

st.header("Option Payoffs")

st.write(
    "An option's **payoff** is what it is worth at expiry. Its **profit** also counts the "
    "premium: the payoff less the premium paid to buy the option, or the premium received "
    "less the payoff for selling it. The chart shows profit, ignoring interest on the premium."
)

with st.expander("Terms used on this page"):
    st.markdown(
        r"""
- **Call / put**: the right to buy / sell a share at a fixed price
- **Strike**: that fixed price
- **Expiry**: when the right ends
- **Premium**: the price paid for the option
- **Long / short**: you bought the option / you sold it
- **Break-even**: the share price at expiry at which there is neither profit nor loss
"""
    )


option_position_type = st.selectbox(
    "Select Option Position Type",
    list(POSITIONS),
    index=0,
    help="Select the type of option position to visualise the payoff.",
)


strike_price = st.number_input(
    "Strike Price",
    min_value=0.0,
    value=100.0,
    step=1.0,
    help="Enter the strike price of the option.",
)

premium = st.number_input(
    "Option Premium",
    min_value=0.0,
    value=10.0,
    step=0.5,
    help="Enter the premium paid/received for the option.",
)

# Generate stock price range for the profit diagram
price_range = strike_price * 0.5
stock_prices = np.linspace(
    max(0, strike_price - price_range), strike_price + price_range, 200
)

position = POSITIONS[option_position_type]
payoff = position.payoff(stock_prices, strike_price, premium)
break_even = position.break_even(strike_price, premium)

# Create the matplotlib figure
fig, ax = plt.subplots(figsize=(10, 6))

# Plot the payoff line
ax.plot(stock_prices, payoff, "b-", linewidth=2, label="Profit/Loss")

# Add zero line
ax.axhline(y=0, color="black", linestyle="-", linewidth=0.5)

# Add strike price vertical line
ax.axvline(
    x=strike_price,
    color="red",
    linestyle="--",
    linewidth=1,
    label=f"Strike: £{strike_price:.2f}",
)

# Add break-even vertical line
if break_even > 0:
    ax.axvline(
        x=break_even,
        color="green",
        linestyle="--",
        linewidth=1,
        label=f"Break-even: £{break_even:.2f}",
    )

# Fill profit/loss regions
ax.fill_between(
    stock_prices,
    payoff,
    0,
    where=(payoff > 0),
    alpha=0.3,
    color="green",
    label="Profit",
)
ax.fill_between(
    stock_prices, payoff, 0, where=(payoff < 0), alpha=0.3, color="red", label="Loss"
)

# Labels and title
ax.set_xlabel("Stock Price at Expiration (£)", fontsize=12)
ax.set_ylabel("Profit/Loss (£)", fontsize=12)
ax.set_title(f"{option_position_type} Profit Diagram", fontsize=14, fontweight="bold")
ax.legend(loc="best")
ax.grid(True, alpha=0.3)

# Create two columns: chart on left, text on right
col_chart, col_text = st.columns([3, 2])

with col_chart:
    st.pyplot(fig)
    plt.close(fig)

with col_text:
    st.markdown("#### Profit at Expiry")

    st.latex(position.formula)
    limit = strike_price - premium
    st.markdown(f"**Max Loss:** {position.max_loss.format(limit=limit)}")
    st.markdown(f"**Max Profit:** {position.max_profit.format(limit=limit)}")

    st.markdown(f"""
Where:
- $S_T$ = Stock price at expiration
- $K$ = Strike price (£{strike_price:.2f})
- Premium = £{premium:.2f}
- Break-even = £{break_even:.2f}
""")
