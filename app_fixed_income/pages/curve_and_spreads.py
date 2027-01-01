import datetime as dt

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st
from pandas.tseries.holiday import USFederalHolidayCalendar

from quant_finance.pricing.bond import (
    FixedRateBond,
    accrued_interest,
    cash_flow_times,
    cash_flows,
    next_business_day,
)
from quant_finance.pricing.spread import analyse_spreads, curve_price
from quant_finance.rates.curve import ZeroCurve, bootstrap_par_curve
from quant_finance.rates.gilt import fetch_gilt_spot_curves, gilt_zero_curve
from quant_finance.rates.treasury import (
    TENOR_YEARS,
    curve_on,
    fetch_treasury_par_yields,
)

st.set_page_config(page_title="Curves and Spreads", page_icon="🏦", layout="wide")
st.header("Zero Curves and Credit Spreads")

st.write(
    "A single yield discounts every payment at the same rate. A **zero curve** gives "
    "each payment date its own rate, taken from government bonds. Measuring a "
    "corporate bond against that curve shows how much extra it pays for its credit "
    "and liquidity risk."
)


with st.expander("Terms used on this page"):
    st.markdown(
        r"""
- **Bond**: a tradable loan paying interest (the **coupon**) and then the sum lent at **maturity**
- **Gilt / Treasury**: a UK / US government bond; a **corporate bond** is issued by a company
- **Yield**: the single yearly rate that discounts all of a bond's payments to its price
- **Zero rate**: the rate for one payment on one date
- **Par yield**: the coupon at which a bond would be priced at exactly 100
- **Credit / liquidity risk**: the risk of not being repaid / of not being able to sell at a fair price
- **Spread**: the extra yield over the government's
- **Clean / dirty price**: without / with the interest **accrued** since the last coupon
- **Settlement / nominal**: the day of payment / the sum repaid at maturity
- **Basis point (bp)**: one hundredth of a percentage point
- **DV01**: the change in value for a one basis point move
"""
    )


@st.cache_data(ttl=6 * 3600, show_spinner="Downloading from the Bank of England...")
def load_gilt_curves() -> pd.DataFrame:
    """This month's gilt spot curves, cached for six hours."""
    return fetch_gilt_spot_curves()


@st.cache_data(ttl=6 * 3600, show_spinner="Downloading yields from FRED...")
def load_treasury_yields(start: dt.date, end: dt.date) -> pd.DataFrame:
    """Treasury par yields over a date range, cached for six hours."""
    return fetch_treasury_par_yields(start=start, end=end)


market = st.radio(
    "Government curve", ["UK gilt", "US Treasury"], horizontal=True, key="market"
)

curve: ZeroCurve
try:
    if market == "UK gilt":
        currency = "£"
        spot = load_gilt_curves()
        curve_date = spot.index[-1].date()
        curve = gilt_zero_curve(spot.iloc[-1])
    else:
        currency = "$"
        today = dt.date.today()
        # Six weeks, to be sure of finding a published curve
        latest = curve_on(
            load_treasury_yields(today - dt.timedelta(days=42), today), today
        )
        curve_date = latest.name.date()
        curve = bootstrap_par_curve(
            {TENOR_YEARS[tenor]: value / 100 for tenor, value in latest.items()}
        )
except Exception as error:  # noqa: BLE001 - shown to the user instead
    st.error(f"Could not load the {market} curve: {error}")
    st.stop()

holidays = None
if market == "US Treasury":
    calendar = USFederalHolidayCalendar()
    days = calendar.holidays(curve_date, curve_date + dt.timedelta(days=14))
    holidays = set(days.date)
settlement = next_business_day(curve_date, holidays)

st.write(
    f"Using the {market} curve of **{curve_date:%d %B %Y}**, with settlement on "
    f"{settlement:%d %B %Y}. The curve is real; **the corporate bond is made up**, so "
    "enter any terms and price."
)

col1, col2, col3 = st.columns(3)
with col1:
    coupon_pct = st.number_input("Coupon (% a year)", 0.0, 20.0, 5.5, 0.125, "%.3f")
    frequency = st.radio("Coupons a year", [2, 1], horizontal=True)
with col2:
    maturity = st.date_input(
        "Maturity date",
        value=dt.date(curve_date.year + 5, 12, 7),
        min_value=curve_date,
        max_value=dt.date(curve_date.year + 60, 12, 31),
        key="maturity",
    )
    nominal = st.number_input(
        "Nominal (face value)", 100, 1_000_000_000, 10_000_000, 1_000_000
    )
with col3:
    price = st.number_input(
        "Clean price per 100", 1.0, 500.0, 100.0, 0.25, "%.4f", key="price"
    )

try:
    bond = FixedRateBond(coupon_pct / 100, maturity, frequency)
    result = analyse_spreads(bond, settlement, curve, price, holidays)
except ValueError as error:
    st.error(f"Cannot measure this bond: {error}.")
    st.stop()

st.markdown("#### Spreads")
columns = st.columns(4)
columns[0].metric("Yield", f"{result.yield_:.3%}")
columns[1].metric("G-spread", f"{result.g_spread * 1e4:.1f} bp")
columns[2].metric("Z-spread", f"{result.z_spread * 1e4:.1f} bp")
columns[3].metric(
    f"Spread DV01 on the nominal ({currency})",
    f"{nominal * result.spread_dv01 / 100:,.0f}",
)
st.write(
    f"The government par yield at this maturity is **{result.government_yield:.3%}**. "
    f"With no spread the bond would be worth **{result.curve_price:.4f}**, against a "
    f"price of {price:.4f}. If the Z-spread widens by one basis point, this holding "
    f"loses about {currency}{nominal * result.spread_dv01 / 100:,.0f}."
)
if result.z_spread < 0:
    st.warning(
        "The spread is **negative**: at this price the bond yields less than the "
        "government curve. For a corporate bond, check the price and the terms."
    )

st.markdown("#### The government curve")
last = float(cash_flow_times(bond, settlement, holidays)[0][-1])
horizon = min(curve.end, max(10.0, last + 2))
# Every rate on the chart is compounded as often as the bond pays coupons, the
# basis of its yield and spread. A par yield needs at least one coupon period
times = np.arange(1 / frequency, horizon + 1e-9, 0.5)
zero_rates = curve.zero_rate(times, frequency)
fig, ax = plt.subplots(figsize=(10, 4))
ax.plot(times, zero_rates * 100, label="Zero rate")
ax.plot(times, [curve.par_yield(t, frequency) * 100 for t in times], label="Par yield")
ax.plot(
    times,
    (zero_rates + result.z_spread) * 100,
    linestyle="--",
    label="Zero rate plus Z-spread",
)
ax.scatter([last], [result.yield_ * 100], color="red", zorder=3, label="Bond yield")
ax.set_xlabel("Years from settlement")
compounding = "once" if frequency == 1 else "twice"
ax.set_ylabel(f"Rate (% a year, compounded {compounding} a year)")
ax.grid(True, alpha=0.3)
ax.legend()
st.pyplot(fig)
plt.close(fig)

st.markdown("#### Discounting each payment")
flow_times, amounts = cash_flow_times(bond, settlement, holidays)
zero = curve.zero_rate(flow_times, frequency)
present = amounts * (1 + (zero + result.z_spread) / frequency) ** (
    -frequency * flow_times
)
st.dataframe(
    pd.DataFrame(
        {
            "Date": [date for date, _ in cash_flows(bond, settlement, holidays)],
            "Years": flow_times.round(3),
            "Payment per 100": amounts.round(4),
            "Zero rate (%)": (zero * 100).round(4),
            "Value today per 100": present.round(4),
        }
    ),
    hide_index=True,
)
accrued = accrued_interest(bond, settlement, holidays)
st.write(
    f"The values total {present.sum():.4f}, which is the dirty price: the clean price "
    f"of {price:.4f} plus accrued interest of {accrued:.4f}."
)

st.markdown("#### Price against Z-spread")
grid = result.z_spread + np.linspace(-0.02, 0.02, 81)
fig, ax = plt.subplots(figsize=(10, 4))
ax.plot(grid * 1e4, [curve_price(bond, settlement, curve, s, holidays) for s in grid])
ax.scatter([result.z_spread * 1e4], [price], color="red", zorder=3, label="Quote")
ax.set_xlabel("Z-spread (bp)")
ax.set_ylabel("Clean price per 100")
ax.grid(True, alpha=0.3)
ax.legend()
st.pyplot(fig)
plt.close(fig)

with st.expander("How these are calculated", expanded=True):
    st.write(
        "Here $y$ is the bond's yield, $y_{\\text{gov}}$ the government par yield at "
        "its maturity, $z_i$ the zero rate to payment $i$ at time $t_i$, $C_i$ the "
        "payment, $P$ the dirty price, $f$ the coupons a year and $s$ the Z-spread."
    )
    st.markdown("**G-spread**: one yield against one yield.")
    latex_g = r"G = y - y_{\text{gov}}"
    st.latex(latex_g)
    st.code(latex_g, language="latex")
    st.markdown("**Z-spread**: one spread added to every zero rate.")
    latex_z = r"P = \sum_i \frac{C_i}{\left(1 + \frac{z_i + s}{f}\right)^{f t_i}}"
    st.latex(latex_z)
    st.code(latex_z, language="latex")
    st.markdown("**Spread DV01**: the fall in price if the spread widens by 1 bp.")
    latex_dv01 = r"\text{SDV01} = \frac{P(s - 0.0001) - P(s + 0.0001)}{2}"
    st.latex(latex_dv01)
    st.code(latex_dv01, language="latex")
    if market == "UK gilt":
        st.write(
            "The zero rates are the Bank of England's fitted gilt curve, converted "
            "from continuous compounding."
        )
    else:
        st.write(
            "The zero rates are bootstrapped from the Treasury par yields: each "
            "discount factor is chosen, shortest maturity first, so that a par bond "
            "prices at 100. Those yields are themselves interpolated estimates, so "
            "treat the curve as an approximation."
        )

st.caption(
    "Source: Bank of England, UK nominal gilt spot curve."
    if market == "UK gilt"
    else "Source: Board of Governors of the Federal Reserve System, H.15, via FRED."
)
