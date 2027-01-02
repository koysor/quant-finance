from datetime import date

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st
from matplotlib.axes import Axes

from quant_finance.volatility.surface import (
    load_smiles,
    published_dates,
    published_folder,
)

st.set_page_config(layout="wide", page_icon="📈")


def days_to(smile: pd.DataFrame) -> str:
    """Time to expiry of a smile, in words."""
    days = round(smile["YearsToExpiry"].iloc[0] * 365)
    return f"{days} day" if days == 1 else f"{days} days"


def draw_smile(axes: Axes, smile: pd.DataFrame, label: str, band: bool) -> None:
    """Plot one smile in per cent, with its bid to ask band if wanted."""
    (line,) = axes.plot(
        smile["LogMoneyness"],
        smile["ImpliedVolatility"] * 100,
        ".-",
        markersize=3,
        linewidth=0.8,
        label=label,
    )
    if band:
        axes.fill_between(
            smile["LogMoneyness"],
            smile["BidVolatility"] * 100,
            smile["AskVolatility"] * 100,
            color=line.get_color(),
            alpha=0.2,
        )


def show_terms() -> None:
    """The glossary."""
    with st.expander("Terms used on this page"):
        st.markdown(
            r"""
- **Option**: the right, but not the duty, to buy (a **call**) or sell (a **put**)
  something at a set price, the **strike** \(K\), on a set **expiry date**.
- **SPX**: the S&P 500 index of large US companies. Its options can only be used
  on the expiry date (they are "European").
- **Volatility**: how much a price moves about, as a yearly percentage.
- **Implied volatility**: the volatility at which the Black-Scholes formula, the
  standard option pricing formula, gives the option's market price.
- **Smile** (or **skew**): implied volatility plotted against strike for one
  expiry date. If the formula's assumptions held, it would be flat.
- **Forward price** \(F\): the price agreed today for the index on the expiry
  date. It is worked out from the prices of calls and puts.
- **Log-moneyness** \(y = \ln(K / F)\): where a strike sits relative to the
  forward. 0 is "at the money", negative values are lower strikes.
- **Bid** and **ask**: the best price on offer to buy and to sell. The shaded
  band runs between the volatilities of the two.
"""
        )


def choose_date() -> date:
    """Ask for a quote date, or stop the page if nothing is published."""
    dates = published_dates(published_folder())
    if not dates:
        st.info("No volatility data has been published here yet.")
        st.stop()
    return st.selectbox(
        "Quote date", dates, index=len(dates) - 1, format_func=lambda d: f"{d:%d %B %Y}"
    )


def show_one_date() -> None:
    """Smiles of several expiries on one date."""
    smiles = load_smiles(published_folder(), choose_date())
    expiries = smiles["Expiration"].unique().tolist()
    # Start with expiries about a month, three months and a year away
    first = smiles.drop_duplicates("Expiration")
    defaults = [
        first["Expiration"].iloc[(first["YearsToExpiry"] - target).abs().argmin()]
        for target in (1 / 12, 0.25, 1.0)
    ]
    chosen = st.multiselect(
        "Expiry dates", expiries, default=list(dict.fromkeys(defaults))
    )
    if not chosen:
        st.info("Choose at least one expiry date.")
        return
    lowest, highest = st.slider("Log-moneyness shown", -3.0, 1.0, (-0.4, 0.2), 0.05)
    band = st.checkbox("Show the bid to ask band", value=True)

    figure, axes = plt.subplots(figsize=(11, 5))
    for expiry in chosen:
        shown = smiles["LogMoneyness"].between(lowest, highest)
        smile = smiles[(smiles["Expiration"] == expiry) & shown]
        if smile.empty:
            continue
        draw_smile(axes, smile, f"{expiry} ({days_to(smile)})", band)
    axes.set_xlabel("log-moneyness ln(K / F)")
    axes.set_ylabel("implied volatility (%)")
    axes.grid(alpha=0.3)
    axes.legend(title="Expiry")
    st.pyplot(figure)
    plt.close(figure)


st.header("Volatility Smile")
st.write(
    "Options on the same index with the same expiry date trade at different implied "
    "volatilities for different strikes. For a share index, low strikes usually cost "
    "more in volatility terms: investors pay up for protection against a fall."
)
show_terms()
show_one_date()
st.caption(
    "Volatilities calculated from SPX end-of-day option quotes supplied by OptionsDX. "
    "Forwards come from put-call parity; each strike uses its out-of-the-money option. "
    "See Gatheral, J. (2006), The Volatility Surface, Wiley."
)
