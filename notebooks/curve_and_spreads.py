import marimo

__generated_with = "0.26.1"
app = marimo.App(width="full")

with app.setup:
    import marimo as mo
    import matplotlib.pyplot as plt
    import numpy as np
    from scipy.optimize import brentq

    # Source: Bank of England, UK nominal gilt spot curve, 17 December 2026.
    # Maturity in years: zero rate in percent, continuously compounded. The Bank
    # published nothing shorter than eight months that day.
    GILT_ZERO = {
        8 / 12: 4.1850,
        1: 4.2927,
        1.5: 4.4131,
        2: 4.4828,
        2.5: 4.5243,
        3: 4.5525,
        3.5: 4.5757,
        4: 4.5983,
        4.5: 4.6230,
        5: 4.6506,
        5.5: 4.6814,
        6: 4.7151,
        6.5: 4.7513,
        7: 4.7897,
        7.5: 4.8297,
        8: 4.8710,
        8.5: 4.9130,
        9: 4.9554,
        9.5: 4.9979,
        10: 5.0402,
    }

    # Source: Federal Reserve H.15 via FRED, Treasury par yields, 17 December 2026.
    # Maturity in years: par yield in percent.
    TREASURY_PAR = {
        1 / 12: 4.31,
        0.25: 4.4,
        0.5: 4.6,
        1: 4.73,
        2: 4.81,
        3: 4.81,
        5: 4.82,
        7: 4.89,
        10: 4.99,
        20: 5.41,
        30: 5.38,
    }


@app.cell
def _():
    mo.md(r"""
    # Zero curves and credit spreads

    This follows on from the **Bond price and yield** notebook. There, a single
    **yield** discounted every payment of a bond at the same rate. But
    money for six months and money for ten years cost different amounts. A
    **zero curve** gives each payment date its own rate, taken from government
    bonds, and lets us ask how much **extra** a company pays to borrow.

    The government curves here are real, for 17 December 2026. The corporate
    bond is made up.
    """)
    return


@app.cell
def _():
    mo.vstack(
        [
            mo.md(r"""
            ## 1. From par yields to discount factors

            A **par yield** is the coupon at which a new government bond would sell
            for exactly its face value. From par yields we can solve for **discount
            factors**: the value today of 1 paid at each date. This section shows how,
            using US Treasury data. Later sections use a UK curve that the Bank of
            England has already built.
            """),
            mo.md(r"""
            **Notation**

            | Symbol | Meaning |
            |:---|:---|
            | $T$ | Years until a bond matures |
            | $y_{\text{par}}$ | Par yield for that maturity, as a decimal (0.05 is 5%) |
            | $D(t)$ | Discount factor: the value today of 1 paid after $t$ years |
            | $k$ | Counts the half-yearly coupons: 1, 2, 3 and so on |
            | $\sum_{k=1}^{2T}$ | "Sum" (capital sigma): add the term for every $k$ from 1 to $2T$, one for each half-yearly coupon |
            """).callout(kind="info"),
            mo.md(r"""
            Take the face value as 1. A bond maturing at $T$ pays half its coupon
            every six months and the face value at the end. Priced at par, it is
            worth 1:

            $$1 = \frac{y_{\text{par}}}{2} \sum_{k=1}^{2T} D\left(\tfrac{k}{2}\right) + D(T)$$

            We solve the shortest maturity first, then each longer one using those
            already found. This is called **bootstrapping**. Maturities of six months
            or less pay only once, and their yields are **simple interest** rates, so
            $D(T) = 1 / (1 + y_{\text{par}} T)$. Between maturities, the logarithm of
            $D(t)$ is taken to be a straight line.

            The table also shows each **zero rate**: the single yearly rate,
            compounded twice a year, that gives that discount factor.
            """),
        ]
    )
    return


@app.cell
def _():
    def bootstrap(par_yields: dict[float, float]) -> tuple[np.ndarray, np.ndarray]:
        """Discount factors on which every semi-annual par bond prices at 100.

        Parameters
        ----------
        par_yields : dict
            Par yield, as a decimal, by maturity in years.

        Returns
        -------
        tuple of numpy.ndarray
            Maturities, starting at zero, and the discount factor at each.
        """
        times, logs = [0.0], [0.0]
        for maturity, rate in sorted(par_yields.items()):
            if maturity <= 0.5:
                # A single payment at simple interest: no earlier factors needed
                log_factor = -np.log1p(rate * maturity)
            else:
                coupons = np.arange(1, round(2 * maturity) + 1) / 2

                def error(x: float) -> float:
                    # x is the unknown log discount factor at this maturity
                    d = np.exp(np.interp(coupons, times + [maturity], logs + [x]))
                    return rate / 2 * d.sum() + d[-1] - 1

                log_factor = brentq(error, -30.0, 5.0, xtol=1e-15)
            times.append(maturity)
            logs.append(log_factor)
        return np.array(times), np.exp(logs)

    mo.show_code()
    return (bootstrap,)


@app.cell
def _():
    mo.md(r"""
    The yields below are US Treasury par yields. Move the slider to shift them
    all, and watch the discount factors respond.
    """)
    return


@app.cell
def _():
    shift_slider = mo.ui.slider(
        start=-200, stop=200, step=25, value=0, label="Shift in par yields (bp)"
    )
    shift_slider
    return (shift_slider,)


@app.cell
def _(bootstrap, shift_slider):
    _par = {t: y / 100 + shift_slider.value / 10_000 for t, y in TREASURY_PAR.items()}
    _times, _factors = bootstrap(_par)
    _rows = [
        {
            "Years": f"{t:.2f}",
            "Par yield (%)": f"{_par[t] * 100:.2f}",
            "Discount factor": f"{d:.6f}",
            "Zero rate (%)": f"{200 * (d ** (-1 / (2 * t)) - 1):.4f}",
        }
        for t, d in zip(_times[1:], _factors[1:])
    ]
    mo.ui.table(_rows, selection=None, pagination=False)
    return


@app.cell
def _():
    mo.vstack(
        [
            mo.md(r"""
            ## 2. The UK gilt curve

            The Bank of England fits a zero curve to gilt (UK government bond) prices
            each day, so there is nothing to bootstrap. The Bank quotes its zero
            rates with continuous compounding, but our bond compounds twice a year,
            so we convert them. It published nothing shorter than eight months that
            day, so the six-month payment uses the eight-month rate.
            """),
            mo.md(r"""
            **Notation**

            | Symbol | Meaning |
            |:---|:---|
            | $z_c$ | Zero rate with continuous compounding, as the Bank quotes it |
            | $z$ | The same zero rate compounded twice a year |
            | $e$ | Euler's number, about 2.718, the base of continuous growth |
            """).callout(kind="info"),
            mo.md(r"""
            $$z = 2 \left( e^{z_c / 2} - 1 \right)$$

            The rest of this notebook uses this curve, because our corporate bond is
            in sterling.
            """),
        ]
    )
    return


@app.cell
def _():
    def gilt_zero_rates(times: np.ndarray) -> np.ndarray:
        """Gilt zero rates compounded twice a year, from the Bank's continuous ones."""
        continuous = np.interp(times, list(GILT_ZERO), list(GILT_ZERO.values())) / 100
        return 2 * np.expm1(continuous / 2)

    mo.show_code()
    return (gilt_zero_rates,)


@app.cell
def _(gilt_zero_rates):
    _times = np.arange(2, 21) / 2
    _fig, _ax = plt.subplots(figsize=(10, 4))
    _ax.plot(_times, gilt_zero_rates(_times) * 100, marker="o")
    _ax.set_xlabel("Years")
    _ax.set_ylabel("Zero rate (%)")
    _ax.grid(True, alpha=0.3)
    _fig.tight_layout()
    _fig
    return


@app.cell
def _():
    mo.md(r"""
    ## 3. A corporate bond

    Choose the terms and price of a made-up company's sterling bond, bought on a
    coupon date. Two functions do the work from here on: one values the bond with
    a rate for each payment, and one finds the constant to add to those rates to
    match a price.
    """)
    return


@app.cell
def _():
    def bond_value(coupon: float, years: int, rates: np.ndarray) -> float:
        """Value per 100 of a semi-annual bond, one discount rate for each payment.

        Parameters
        ----------
        coupon : float
            Annual coupon rate as a decimal.
        years : int
            Whole years to maturity, settling on a coupon date.
        rates : numpy.ndarray or float
            Rate for each payment (or one rate for all), compounded twice a year.
        """
        times = np.arange(1, 2 * years + 1) / 2
        amounts = np.full(2 * years, 100 * coupon / 2)
        amounts[-1] += 100
        return float(np.sum(amounts * (1 + rates / 2) ** (-2 * times)))

    def solve_rate(price: float, coupon: float, years: int, base: np.ndarray) -> float:
        """The constant added to ``base`` rates that gives the price.

        With ``base`` zero this is the yield; with the zero curve it is the Z-spread.
        """
        return brentq(lambda s: bond_value(coupon, years, base + s) - price, -0.5, 2.0)

    mo.show_code()
    return bond_value, solve_rate


@app.cell
def _():
    coupon_slider = mo.ui.slider(
        start=0.0, stop=10.0, step=0.25, value=5.5, label="Coupon (% a year)"
    )
    years_slider = mo.ui.slider(
        start=1, stop=10, step=1, value=5, label="Years to maturity"
    )
    price_slider = mo.ui.slider(
        start=80.0, stop=120.0, step=0.25, value=100.0, label="Price per 100"
    )
    mo.vstack([coupon_slider, years_slider, price_slider])
    return coupon_slider, price_slider, years_slider


@app.cell
def _(coupon_slider, gilt_zero_rates, price_slider, years_slider):
    coupon = coupon_slider.value / 100
    years = years_slider.value
    price = price_slider.value
    times = np.arange(1, 2 * years + 1) / 2
    zero = gilt_zero_rates(times)
    return coupon, price, times, years, zero


@app.cell
def _():
    mo.vstack(
        [
            mo.md(r"""
            ## 4. G-spread

            The simplest comparison is one yield against another.
            """),
            mo.md(r"""
            **Notation**

            | Symbol | Meaning |
            |:---|:---|
            | $y$ | The bond's yield: the one rate that discounts all its payments to its price |
            | $y_{\text{gov}}$ | The government par yield for the same maturity |
            | $G$ | The G-spread. A basis point (bp) is one hundredth of 1% |
            """).callout(kind="info"),
            mo.md(r"""
            $$G = y - y_{\text{gov}}$$
            """),
        ]
    )
    return


@app.cell
def _(coupon, price, solve_rate, years, zero):
    # The bond's yield: the same constant rate for every payment
    yield_ = solve_rate(price, coupon, years, 0.0)
    # The government par yield, from the zero curve's discount factors
    _times = np.arange(1, 2 * years + 1) / 2
    _factors = (1 + zero / 2) ** (-2 * _times)
    government = 2 * (1 - _factors[-1]) / _factors.sum()
    g_spread = yield_ - government
    mo.show_code()
    return g_spread, government, yield_


@app.cell
def _(g_spread, government, years, yield_):
    mo.md(f"""
    | | Rate |
    |:---|---:|
    | The bond's yield | {yield_:.3%} |
    | Government par yield for {years} years | {government:.3%} |
    | **G-spread** | **{g_spread * 1e4:.1f} bp** |

    The government par yield is the coupon at which a gilt of this maturity would
    be worth 100 on the curve above. A positive G-spread means the company pays
    more than the government to borrow.
    """)
    return


@app.cell
def _():
    mo.vstack(
        [
            mo.md(r"""
            ## 5. Z-spread

            The G-spread compares two single rates. The **Z-spread** uses the whole
            curve: it is the one number which, added to every zero rate, makes the
            discounted payments equal the price.
            """),
            mo.md(r"""
            **Notation**

            | Symbol | Meaning |
            |:---|:---|
            | $P$ | The bond's price per 100 (on a coupon date, so no interest has built up) |
            | $i$ | Which payment: 1 for the first, 2 for the second, and so on |
            | $C_i$ | The amount of payment $i$ |
            | $t_i$ | Years until payment $i$ |
            | $z_i$ | The zero rate to payment $i$ |
            | $s$ | The Z-spread |
            """).callout(kind="info"),
            mo.md(r"""
            $$P = \sum_i \frac{C_i}{\left(1 + (z_i + s)/2\right)^{2 t_i}}$$
            """),
        ]
    )
    return


@app.cell
def _(coupon, price, solve_rate, times, years, zero):
    spread = solve_rate(price, coupon, years, zero)
    amounts = np.full(2 * years, 100 * coupon / 2)
    amounts[-1] += 100
    present = amounts * (1 + (zero + spread) / 2) ** (-2 * times)
    mo.show_code()
    return amounts, present, spread


@app.cell
def _(amounts, bond_value, coupon, present, price, spread, times, years, zero):
    _rows = [
        {
            "Years": f"{t:g}",
            "Payment": f"{a:.4f}",
            "Zero rate (%)": f"{z * 100:.4f}",
            "Plus spread (%)": f"{(z + spread) * 100:.4f}",
            "Value today": f"{v:.4f}",
        }
        for t, a, z, v in zip(times, amounts, zero, present)
    ]
    mo.vstack(
        [
            mo.md(
                f"With no spread, the bond would be worth "
                f"**{bond_value(coupon, years, zero):.4f}**. To bring that to "
                f"{price:.4f}, add a **Z-spread of {spread * 1e4:.1f} bp**."
            ),
            mo.ui.table(_rows, selection=None, pagination=True, page_size=10),
            mo.md(f"Total **{present.sum():.4f}**, against a price of {price:.4f}."),
        ]
    )
    return


@app.cell
def _():
    mo.vstack(
        [
            mo.md(r"""
            ## 6. Spread DV01

            What if the market comes to think the company is riskier, and the
            spread widens by one basis point?
            """),
            mo.md(r"""
            **Notation**

            | Symbol | Meaning |
            |:---|:---|
            | $\text{SDV01}$ | Spread DV01: the fall in price for a 1 bp wider Z-spread |
            | $P(s)$ | The price when the Z-spread is $s$ |
            | $0.0001$ | One basis point written as a decimal |
            """).callout(kind="info"),
            mo.md(r"""
            We reprice one basis point either side and halve the difference:

            $$\text{SDV01} = \frac{P(s - 0.0001) - P(s + 0.0001)}{2}$$
            """),
        ]
    )
    return


@app.cell
def _(bond_value, coupon, spread, years, zero):
    _down = bond_value(coupon, years, zero + spread - 0.0001)
    _up = bond_value(coupon, years, zero + spread + 0.0001)
    sdv01 = (_down - _up) / 2
    mo.show_code()
    return (sdv01,)


@app.cell
def _(sdv01):
    mo.md(f"""
    The price falls by **{sdv01:.4f}** per 100, or about
    **£{sdv01 * 100_000:,.0f}** on £10 million of the bond.

    The price would fall by exactly the same amount if every government zero
    rate rose by one basis point instead: only the sum of zero rate and spread
    appears in the price.
    """)
    return


@app.cell
def _():
    mo.md(r"""
    ## Predict, then reveal

    Suppose the bond's price **rises by 1**, and the government curve does not
    move. Does the Z-spread rise or fall? Roughly how far? Decide before opening
    the answer.
    """)
    return


@app.cell
def _(coupon, price, sdv01, solve_rate, spread, years, zero):
    _higher = solve_rate(price + 1, coupon, years, zero)
    mo.accordion(
        {
            "Show the answer": mo.md(f"""
            It **falls**. At a price of {price:.2f} the Z-spread is
            {spread * 1e4:.1f} bp, and at {price + 1:.2f} it is
            {_higher * 1e4:.1f} bp: a change of {(_higher - spread) * 1e4:.1f} bp.

            Paying more for the same payments means earning less, and with the
            government curve fixed, all of that comes out of the spread. You can
            estimate the size from the spread DV01: each basis point is worth
            {sdv01:.4f} per 100, so a price change of 1 is about
            {1 / sdv01:.0f} basis points.
            """)
        }
    )
    return


@app.cell
def _():
    mo.callout(
        mo.md(
            "**Take away.** A yield is one rate for the whole bond; a zero curve has "
            "one for each date. The G-spread compares yields, while the Z-spread adds "
            "the same amount to every point on the curve. "
            "A spread is not only the chance of default: it also pays for how hard "
            "the bond is to sell. It depends on the curve chosen too, so two "
            "systems quoting different spreads may both be right."
        ),
        kind="info",
    )
    return


if __name__ == "__main__":
    app.run()
