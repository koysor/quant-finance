import datetime as dt
from dataclasses import replace

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

from quant_finance.pricing.bond import (
    FixedRateBond,
    bond_risk,
    business_days_before,
    cash_flows,
    dirty_price,
    england_bank_holidays,
    yield_from_price,
)

st.set_page_config(page_title="Bond Calculator", page_icon="🏦", layout="wide")
st.header("Bond Price and Yield Calculator")

st.write(
    "Price a UK gilt or a US Treasury bond from its yield, or find the yield from a "
    "price, and see the risk. Enter any bond's terms: the values shown to start with "
    "are made up, and nothing here is a live market price."
)


def next_business_day(day: dt.date) -> dt.date:
    day += dt.timedelta(days=1)
    while day.weekday() >= 5 or day in england_bank_holidays(day.year):
        day += dt.timedelta(days=1)
    return day


market = st.radio("Bond type", ["UK gilt", "US Treasury"], horizontal=True)

col1, col2, col3 = st.columns(3)
with col1:
    coupon_pct = st.number_input("Coupon (% a year)", 0.0, 20.0, 4.0, 0.125, "%.3f")
    maturity = st.date_input(
        "Maturity date",
        value=dt.date(2036, 12, 7),
        min_value=dt.date(1990, 1, 1),
        max_value=dt.date(2080, 12, 31),
    )
with col2:
    settlement = st.date_input(
        "Settlement date",
        value=next_business_day(dt.date.today()),
        min_value=dt.date(1990, 1, 1),
        max_value=dt.date(2080, 12, 31),
        help="Gilts and Treasuries usually settle one business day after the trade",
    )
    nominal = st.number_input(
        "Nominal (face value)", 100, 1_000_000_000, 10_000_000, 1_000_000
    )
with col3:
    quote = st.radio("Quote by", ["Yield", "Clean price"], horizontal=True)
    if quote == "Yield":
        yield_pct = st.number_input("Yield (%)", -2.0, 30.0, 5.0, 0.01, "%.4f")
    else:
        price = st.number_input("Clean price per 100", 1.0, 500.0, 92.0, 0.01, "%.4f")

if settlement >= maturity:
    st.error("The settlement date must be before the maturity date.")
    st.stop()

if market == "UK gilt":
    currency = "£"
    bond = FixedRateBond.gilt(coupon_pct / 100, maturity)
else:
    currency = "$"
    bond = FixedRateBond.treasury(coupon_pct / 100, maturity)

if quote == "Yield":
    yield_ = yield_pct / 100
else:
    yield_ = yield_from_price(bond, settlement, price)
    if np.isnan(yield_):
        st.error("No yield gives that price.")
        st.stop()

risk = bond_risk(bond, settlement, yield_)

st.markdown("#### Quote")
columns = st.columns(4)
columns[0].metric("Clean price", f"{risk.clean_price:.4f}")
columns[1].metric("Accrued interest", f"{risk.accrued_interest:.4f}")
columns[2].metric("Dirty price", f"{risk.dirty_price:.4f}")
columns[3].metric("Yield", f"{yield_:.4%}")
st.write(
    f"Settlement amount on {currency}{nominal:,.0f} nominal: "
    f"**{currency}{nominal * risk.dirty_price / 100:,.2f}**"
)

flows = cash_flows(bond, settlement)
if risk.accrued_interest < 0:
    st.warning(
        "This settlement date is in the **ex-dividend** period: the seller keeps the "
        "next coupon, so accrued interest is negative."
    )

st.markdown("#### Risk")
columns = st.columns(4)
columns[0].metric("Modified duration", f"{risk.modified_duration:.3f}")
columns[1].metric("Macaulay duration (years)", f"{risk.macaulay_duration:.3f}")
columns[2].metric(
    f"DV01 on the nominal ({currency})", f"{nominal * risk.dv01 / 100:,.0f}"
)
columns[3].metric("Convexity", f"{risk.convexity:.2f}")
st.write(
    f"A one basis point rise in yield lowers the value of this holding by about "
    f"{currency}{nominal * risk.dv01 / 100:,.0f}."
)

st.markdown("#### Why might another price differ?")
auction = replace(bond, convention="treasury")
alternative = float(dirty_price(auction, settlement, yield_))
difference = risk.dirty_price - alternative
st.write(
    "At the same yield, simple interest for the part period (the US Treasury "
    f"auction method) gives a dirty price of **{alternative:.4f}**, "
    f"a difference of {difference:+.4f} per 100, or "
    f"{currency}{nominal * difference / 100:+,.0f} on this trade. A quote is only "
    "comparable with another when both use the same yield convention."
)

st.markdown("#### Price against yield")
grid = np.linspace(max(yield_ - 0.03, -0.02), yield_ + 0.03, 121)
accrued = risk.accrued_interest
fig, ax = plt.subplots(figsize=(10, 4))
ax.plot(grid * 100, dirty_price(bond, settlement, grid) - accrued, label="Price")
ax.plot(
    grid * 100,
    risk.clean_price - risk.dv01 * (grid - yield_) * 10_000,
    linestyle="--",
    label="Duration estimate",
)
ax.scatter([yield_ * 100], [risk.clean_price], color="red", zorder=3, label="Quote")
ax.set_xlabel("Yield (%)")
ax.set_ylabel("Clean price per 100")
ax.grid(True, alpha=0.3)
ax.legend()
st.pyplot(fig)
plt.close(fig)

st.markdown("#### Cash flows")
st.dataframe(
    pd.DataFrame(
        [
            {
                "Coupon date": date,
                f"Received on the nominal ({currency})": nominal * amount / 100,
            }
            for date, amount in flows
        ]
    ),
    hide_index=True,
)
if bond.ex_dividend_days:
    st.caption(
        "Ex-dividend date for the next coupon date: "
        f"{business_days_before(flows[0][0], bond.ex_dividend_days):%d %B %Y} "
        "(seven business days before the coupon)."
    )

st.markdown("#### The formula")
st.write(
    "The dirty price is the present value of the payments. With $w$ the fraction of "
    "a coupon period to the next payment, $f$ payments a year and $n$ full periods "
    "after the next payment date:"
)
latex_price = r"""P = v^{w} \left( \sum_{i=0}^{n} \frac{100c}{f} v^{i} + 100 v^{n} \right),
\qquad v = \frac{1}{1 + y/f}"""
st.latex(latex_price)
st.code(latex_price, language="latex")
st.write(
    "A US Treasury quote uses this formula too, except once only the final payment "
    "remains, when it switches to simple interest. Coupon dates are not moved for "
    "weekends, and accrual is actual/actual. Ex-dividend dates use England and Wales "
    "bank holidays. New issues with short or long first coupons are supported by the "
    "library but not by this page."
)
