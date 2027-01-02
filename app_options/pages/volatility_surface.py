from datetime import date

import matplotlib.pyplot as plt
import numpy as np
import streamlit as st
from matplotlib.figure import Figure
from numpy.typing import NDArray

from quant_finance.volatility.surface import (
    load_smiles,
    published_dates,
    published_folder,
    volatility_grid,
)

st.set_page_config(layout="wide", page_icon="📈")

LOG_MONEYNESS = np.linspace(-0.2, 0.1, 61)
DAYS = np.linspace(14, 730, 60)


def show_terms() -> None:
    """The glossary."""
    with st.expander("Terms used on this page"):
        st.markdown(
            r"""
- **Option**: the right, but not the duty, to buy or sell something at a set
  price, the **strike** \(K\), on a set **expiry date**. Here the thing is the
  **SPX**, the S&P 500 index of large US companies.
- **Implied volatility**: how much the market expects the price to move about,
  as a yearly percentage, worked out from an option's price.
- **Volatility surface**: implied volatility for every strike and expiry date.
- **Smile** (or **skew**): a slice through the surface at one expiry date.
- **Term structure**: a slice through the surface at one strike, showing how
  volatility changes with time to expiry.
- **Forward price** \(F\): the price agreed today for the index on a later date.
- **Log-moneyness** \(y = \ln(K / F)\): where a strike sits relative to the
  forward. 0 is "at the money", negative values are lower strikes.
- **Total variance** \(w = \sigma^2 T\): volatility \(\sigma\) squared, times the
  years to expiry \(T\).
- **Arbitrage**: a trade that cannot lose and may gain. A realistic surface
  allows none.
"""
        )


def draw_surface(grid: NDArray[np.float64], elevation: int, azimuth: int) -> Figure:
    """Three-dimensional view of the surface, in per cent."""
    figure = plt.figure(figsize=(8, 6))
    axes = figure.add_subplot(projection="3d")
    moneyness, days = np.meshgrid(LOG_MONEYNESS, DAYS)
    axes.plot_surface(moneyness, days, grid * 100, cmap="viridis")
    axes.set_xlabel("log-moneyness")
    axes.set_ylabel("days to expiry")
    axes.set_zlabel("implied volatility (%)")
    axes.view_init(elev=elevation, azim=azimuth)
    return figure


def draw_heatmap(grid: NDArray[np.float64]) -> Figure:
    """The same surface seen from above, with volatility as colour."""
    figure, axes = plt.subplots(figsize=(8, 6))
    mesh = axes.pcolormesh(LOG_MONEYNESS, DAYS, grid * 100, cmap="viridis")
    figure.colorbar(mesh, ax=axes, label="implied volatility (%)")
    axes.set_xlabel("log-moneyness ln(K / F)")
    axes.set_ylabel("days to expiry")
    return figure


def show_surface(dates: list[date]) -> None:
    """Surface and heatmap of one date."""
    quote_date = st.selectbox(
        "Quote date", dates, index=len(dates) - 1, format_func=lambda d: f"{d:%d %B %Y}"
    )
    left, right = st.columns(2)
    elevation = left.slider("Tilt", 0, 60, 25)
    azimuth = right.slider("Rotation", -180, 180, -50)
    grid = volatility_grid(
        load_smiles(published_folder(), quote_date), LOG_MONEYNESS, DAYS
    )
    for column, figure in (
        (left, draw_surface(grid, elevation, azimuth)),
        (right, draw_heatmap(grid)),
    ):
        column.pyplot(figure)
        plt.close(figure)


def show_term_structures(dates: list[date]) -> None:
    """At-the-money volatility against time, for every published date."""
    st.subheader("At-the-money term structure")
    st.write(
        "On a calm day longer options usually have the higher volatility. In a "
        "crisis the order reverses, as the market expects the turmoil to pass."
    )
    figure, axes = plt.subplots(figsize=(11, 4))
    for quote_date in dates:
        smiles = load_smiles(published_folder(), quote_date)
        volatility = volatility_grid(smiles, [0.0], DAYS)[:, 0]
        axes.plot(DAYS, volatility * 100, label=f"{quote_date:%d %B %Y}")
    axes.set_xlabel("days to expiry")
    axes.set_ylabel("implied volatility (%)")
    axes.grid(alpha=0.3)
    axes.legend()
    st.pyplot(figure)
    plt.close(figure)


st.header("Volatility Surface")
st.write(
    "The surface puts the smiles of every expiry date side by side. Gaps between "
    "quotes are filled by straight lines in total variance. This is not yet a fitted "
    "model, and it has not been checked for arbitrage. Blank areas have no quotes."
)
show_terms()
published = published_dates(published_folder())
if not published:
    st.info("No volatility data has been published here yet.")
    st.stop()
show_surface(published)
show_term_structures(published)
st.caption(
    "Volatilities calculated from SPX end-of-day option quotes supplied by OptionsDX. "
    "See Gatheral, J. (2006), The Volatility Surface, Wiley."
)
