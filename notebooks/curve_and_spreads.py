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


@app.function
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
            log_factor = -2 * maturity * np.log1p(rate / 2)
        else:
            coupons = np.arange(1, round(2 * maturity) + 1) / 2

            def error(x: float) -> float:
                d = np.exp(np.interp(coupons, times + [maturity], logs + [x]))
                return rate / 2 * d.sum() + d[-1] - 1

            log_factor = brentq(error, -30.0, 5.0, xtol=1e-15)
        times.append(maturity)
        logs.append(log_factor)
    return np.array(times), np.exp(logs)


@app.function
def gilt_zero_rates(times: np.ndarray) -> np.ndarray:
    """Gilt zero rates compounded twice a year, from the Bank's continuous ones."""
    continuous = np.interp(times, list(GILT_ZERO), list(GILT_ZERO.values())) / 100
    return 2 * np.expm1(continuous / 2)


@app.function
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


@app.function
def solve_rate(price: float, coupon: float, years: int, base: np.ndarray) -> float:
    """The constant added to ``base`` rates that gives the price.

    With ``base`` zero this is the yield; with the zero curve it is the Z-spread.
    """
    return brentq(lambda s: bond_value(coupon, years, base + s) - price, -0.5, 2.0)


@app.cell
def _():
    mo.md(r"""
    # Zero curves and credit spreads

    A single **yield** discounts every payment of a bond at the same rate. But
    money for six months and money for ten years cost different amounts. A
    **zero curve** gives each payment date its own rate, taken from government
    bonds, and lets us ask how much **extra** a company pays to borrow.

    The government curves here are real, for 17 December 2026. The corporate
    bond is made up.
    """)
    return


@app.cell
def _():
    mo.md(r"""
    ## 1. From par yields to discount factors

    A **par yield** is the coupon at which a new government bond would sell for
    exactly 100. From it we can solve for **discount factors**: the value today
    of 1 paid at each date. For a bond maturing at $T$ with par yield $c$:

    $$1 = \frac{c}{2} \sum_{k=1}^{2T} D\left(\tfrac{k}{2}\right) + D(T)$$

    We solve the shortest maturity first, then each longer one using those
    already found. This is called **bootstrapping**. Between maturities, the
    logarithm of $D$ is taken to be a straight line. The yields below are US
    Treasury par yields; move the slider to shift them all.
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
def _(shift_slider):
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
    mo.md(r"""
    ## 2. The UK gilt curve

    The Bank of England fits a zero curve to gilt prices each day, so there is
    nothing to bootstrap. It quotes continuously compounded rates, which we
    convert to the twice-a-year compounding used by the bond:

    $$z = 2 \left( e^{z_c / 2} - 1 \right)$$

    The rest of this notebook uses this curve.
    """)
    return


@app.cell
def _():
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

    Choose the terms and price of a made-up company's sterling bond.
    """)
    return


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
def _(coupon_slider, price_slider, years_slider):
    coupon = coupon_slider.value / 100
    years = years_slider.value
    price = price_slider.value
    times = np.arange(1, 2 * years + 1) / 2
    zero = gilt_zero_rates(times)
    yield_ = solve_rate(price, coupon, years, 0.0)
    spread = solve_rate(price, coupon, years, zero)
    _factors = (1 + zero / 2) ** (-2 * times)
    government = 2 * (1 - _factors[-1]) / _factors.sum()
    return coupon, government, price, spread, times, years, yield_, zero


@app.cell
def _(coupon, government, years, yield_, zero):
    mo.md(f"""
    ## 4. G-spread

    The simplest comparison is one yield against another:

    | | Rate |
    |---|---|
    | The bond's yield | {yield_:.3%} |
    | Government par yield for {years} years | {government:.3%} |
    | **G-spread** | **{(yield_ - government) * 1e4:.1f} bp** |

    With no spread at all, the bond would be worth
    **{bond_value(coupon, years, zero):.4f}**.
    """)
    return


@app.cell
def _():
    mo.md(r"""
    ## 5. Z-spread

    The G-spread compares two single rates. The **Z-spread** uses the whole
    curve: it is the one number $s$ which, added to every zero rate $z_i$, makes
    the discounted payments $C_i$ equal the price:

    $$P = \sum_i \frac{C_i}{\left(1 + (z_i + s)/2\right)^{2 t_i}}$$
    """)
    return


@app.cell
def _(coupon, price, spread, times, years, zero):
    _amounts = np.full(2 * years, 100 * coupon / 2)
    _amounts[-1] += 100
    _present = _amounts * (1 + (zero + spread) / 2) ** (-2 * times)
    _rows = [
        {
            "Years": f"{t:g}",
            "Payment": f"{a:.4f}",
            "Zero rate (%)": f"{z * 100:.4f}",
            "Plus spread (%)": f"{(z + spread) * 100:.4f}",
            "Value today": f"{v:.4f}",
        }
        for t, a, z, v in zip(times, _amounts, zero, _present)
    ]
    mo.vstack(
        [
            mo.md(f"**Z-spread: {spread * 1e4:.1f} bp**"),
            mo.ui.table(_rows, selection=None, pagination=True, page_size=10),
            mo.md(f"Total **{_present.sum():.4f}**, against a price of {price:.4f}."),
        ]
    )
    return


@app.cell
def _(coupon, spread, years, zero):
    _down = bond_value(coupon, years, zero + spread - 0.0001)
    _up = bond_value(coupon, years, zero + spread + 0.0001)
    _sdv01 = (_down - _up) / 2
    mo.md(f"""
    ## 6. Spread DV01

    What if the market comes to think the company is riskier, and the spread
    widens by one basis point? Repricing gives a fall of **{_sdv01:.4f}** per
    100, or about **£{_sdv01 * 100_000:,.0f}** on £10 million of the bond.

    This is very close to the fall from government yields rising by one basis
    point, because a fixed coupon bond cannot tell which part of its discount
    rate moved.
    """)
    return


@app.cell
def _():
    mo.callout(
        mo.md(
            "A spread is not only the chance of default: it also pays for how hard "
            "the bond is to sell. It depends on the curve chosen too, so two "
            "systems quoting different spreads may both be right."
        ),
        kind="info",
    )
    return


if __name__ == "__main__":
    app.run()
