import datetime as dt

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st
from pandas.tseries.holiday import USFederalHolidayCalendar

from quant_finance.pricing.bond import (
    FixedRateBond,
    bond_risk,
    business_days_before,
    cash_flows,
    dirty_price,
    next_business_day,
    price_in_32nds,
    yield_from_price,
)

st.set_page_config(page_title="Bond Calculator", page_icon="🏦", layout="wide")
st.header("Bond Price and Yield Calculator")

st.write(
    "Price a UK gilt or a US Treasury bond from its yield, or find the yield from a "
    "price, and see the risk. Enter any bond's terms: the values shown to start with "
    "are made up, and nothing here is a live market price."
)


with st.expander("Terms used on this page"):
    st.markdown(
        r"""
- **Bond**: a loan that can be traded: it pays interest and then returns the sum lent
- **Gilt / Treasury**: a bond issued by the UK / US government
- **Coupon**: the yearly interest, as a percentage of the sum lent
- **Nominal (face value)**: the sum repaid at **maturity**, the bond's final date
- **Yield**: the single yearly rate that discounts all the payments to today's price
- **Present value**: what a later payment is worth today
- **Settlement**: the day the money and the bond change hands
- **Accrued interest**: the share of the next coupon earned by the seller since the last one
- **Clean / dirty price**: the quoted price without accrued interest / the amount actually paid, which includes it
- **Basis point (bp)**: one hundredth of a percentage point
- **Duration, DV01 and convexity**: measures of how the price responds to the yield, explained under **Risk** below
- **Actual/actual**: interest accrues by the actual number of days out of the actual days in the coupon period
"""
    )


market = st.radio("Bond type", ["UK gilt", "US Treasury"], horizontal=True)

today = dt.date.today()
us_holidays = None
if market == "US Treasury":
    calendar = USFederalHolidayCalendar()
    us_holidays = set(calendar.holidays(today, today + dt.timedelta(days=14)).date)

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
        value=next_business_day(today, us_holidays),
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

with st.expander("What these risk measures mean", expanded=True):
    st.write(
        "Below, $P$ is the dirty price per 100, $y$ the yield as a decimal, and "
        "$t_i$ and $\\text{PV}_i$ the time in years to payment $i$ and its present "
        "value. The worked figures use the bond entered above."
    )

    st.markdown("**Macaulay duration**: the average time to the payments.")
    latex_macaulay = r"D_{\text{mac}} = \frac{\sum_i t_i \, \text{PV}_i}{P}"
    st.latex(latex_macaulay)
    st.code(latex_macaulay, language="latex")
    st.write(
        "Each payment's time is weighted by its share of today's value. Here it is "
        f"**{risk.macaulay_duration:.3f} years**."
    )

    st.markdown(
        "**Modified duration**: the fraction of value lost per unit rise in yield."
    )
    latex_modified = r"D_{\text{mod}} = -\frac{1}{P} \frac{dP}{dy}"
    st.latex(latex_modified)
    st.code(latex_modified, language="latex")
    st.write(
        f"Here it is **{risk.modified_duration:.3f}**: a rise in yield of one "
        "percentage point lowers the value by roughly "
        f"{risk.modified_duration:.2f}%."
    )
    # Simple interest on a single remaining payment breaks the usual relation
    if bond.convention == "gilt" or len(flows) > 1:
        st.write(
            "With compound interest it also equals "
            f"$D_{{\\text{{mac}}}} / (1 + y/2)$ = {risk.macaulay_duration:.3f} / "
            f"{1 + yield_ / 2:.5f}."
        )

    st.markdown("**DV01**: the fall in price for a one basis point rise in yield.")
    latex_dv01 = r"\text{DV01} = -\frac{dP}{dy} \times 0.0001"
    st.latex(latex_dv01)
    st.code(latex_dv01, language="latex")
    st.write(
        f"Per 100 it is {risk.modified_duration:.3f} × {risk.dirty_price:.4f} × "
        f"0.0001 = **{risk.dv01:.5f}**, or "
        f"**{currency}{nominal * risk.dv01 / 100:,.0f}** on the nominal."
    )

    st.markdown("**Convexity**: how much the price-yield line curves.")
    latex_convexity = r"\mathcal{C} = \frac{1}{P} \frac{d^2P}{dy^2}"
    st.latex(latex_convexity)
    st.code(latex_convexity, language="latex")
    move = 0.01
    actual = float(dirty_price(bond, settlement, yield_ + move)) - risk.dirty_price
    duration_only = -risk.modified_duration * risk.dirty_price * move
    with_convexity = duration_only + 0.5 * risk.convexity * risk.dirty_price * move**2
    st.write(
        f"Here it is **{risk.convexity:.2f}**. Duration assumes a straight line, and "
        "convexity corrects for the curve, which matters for large moves. For a rise "
        "of one percentage point (100 basis points), the price per 100 changes by:"
    )
    st.markdown(
        "| Estimate | Price change |\n|---|---|\n"
        f"| Duration only | {duration_only:+.4f} |\n"
        f"| Duration and convexity | {with_convexity:+.4f} |\n"
        f"| Full repricing | {actual:+.4f} |"
    )

st.markdown("#### UK gilt and US Treasury compared")
st.write(
    "The same coupon, maturity, settlement date and yield, priced under each "
    "market's rules. In an ordinary mid-period trade the gilt and US market prices "
    "are identical. Try a settlement date in the week before a coupon, or in the "
    "bond's last six months, to see them part."
)
conventions = {
    "UK gilt": FixedRateBond.gilt(coupon_pct / 100, maturity),
    "US Treasury (market)": FixedRateBond.treasury(coupon_pct / 100, maturity),
    "US Treasury (auction)": FixedRateBond.treasury(
        coupon_pct / 100, maturity, convention="treasury"
    ),
}
comparison = {}
for name, other in conventions.items():
    other_risk = bond_risk(other, settlement, yield_)
    comparison[name] = {
        "Clean price": f"{other_risk.clean_price:.4f}",
        "Accrued interest": f"{other_risk.accrued_interest:.4f}",
        "Dirty price": f"{other_risk.dirty_price:.4f}",
        "DV01 per 100": f"{other_risk.dv01:.5f}",
        "Ex-dividend period": "7 business days" if other.ex_dividend_days else "None",
        "Price as usually written": (
            f"{other_risk.clean_price:.3f}"
            if name == "UK gilt"
            else price_in_32nds(other_risk.clean_price)
        ),
    }
st.table(pd.DataFrame(comparison))
st.caption(
    "US Treasuries are quoted in points and thirty-seconds: 92-16 means 92 and "
    "16/32, and + adds half a thirty-second. The figures ignore the difference "
    "between pounds and dollars: all are per 100 nominal."
)

st.markdown("#### Price against yield")
# Stop at -2% unless the quote itself is that low, so it stays on the line
low = max(yield_ - 0.03, min(-0.02, yield_ - 0.01))
grid = np.linspace(low, yield_ + 0.03, 121)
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
    "The dirty price is the present value of the payments. With $c$ the annual "
    "coupon rate and $y$ the yield, both as decimals, $w$ the fraction of a coupon "
    "period to the next payment date, $f$ payments a year and $n$ full periods "
    "after that date:"
)
latex_price = r"""P = v^{w} \left( \sum_{i=0}^{n} \frac{100c}{f} v^{i} + 100 v^{n} \right),
\qquad v = \frac{1}{1 + y/f}"""
st.latex(latex_price)
st.code(latex_price, language="latex")
st.write(
    "A US Treasury quote uses this formula too, except once only the final payment "
    "remains, when it switches to simple interest. Coupon dates are not moved for "
    "weekends, and accrual is actual/actual. In an ex-dividend period the next "
    "coupon (the $i = 0$ term) is left out. Ex-dividend dates use England and Wales "
    "bank holidays. New issues with short or long first coupons are supported by the "
    "library but not by this page."
)
