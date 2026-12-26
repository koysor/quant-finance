import marimo

__generated_with = "0.26.1"
app = marimo.App(width="full")

with app.setup:
    import marimo as mo
    import matplotlib.pyplot as plt
    import numpy as np
    from scipy.optimize import brentq


@app.function
def cash_flows(
    coupon: float, periods: int, stub: float = 1.0
) -> tuple[np.ndarray, np.ndarray]:
    """Times and amounts of a semi-annual bond's payments, per 100 nominal.

    Parameters
    ----------
    coupon : float
        Annual coupon rate as a decimal.
    periods : int
        Number of coupons still to be paid.
    stub : float
        Time to the next coupon as a fraction of a six-month period.

    Returns
    -------
    tuple of numpy.ndarray
        Times in six-month periods, and amounts.
    """
    times = stub + np.arange(periods)
    amounts = np.full(periods, 100 * coupon / 2)
    amounts[-1] += 100
    return times, amounts


@app.function
def dirty_price(
    coupon: float, yield_: float, periods: int, stub: float = 1.0, simple: bool = False
) -> float:
    """Present value of the payments at a yield compounded twice a year.

    With ``simple`` the part period before the next coupon is discounted with
    simple interest, as at US Treasury auctions; otherwise compound interest
    is used throughout, as in the gilt market.
    """
    times, amounts = cash_flows(coupon, periods, stub)
    v = 1 / (1 + yield_ / 2)
    if simple:
        return np.sum(amounts * v ** (times - stub)) / (1 + stub * yield_ / 2)
    return np.sum(amounts * v**times)


@app.function
def accrued_interest(coupon: float, stub: float) -> float:
    """Share of the next coupon earned by the seller."""
    return (1 - stub) * 100 * coupon / 2


@app.function
def yield_from_price(
    coupon: float, clean: float, periods: int, stub: float = 1.0
) -> float:
    """The yield at which the bond has the given clean price."""
    target = clean + accrued_interest(coupon, stub)
    return brentq(lambda y: dirty_price(coupon, y, periods, stub) - target, -0.5, 2.0)


@app.function
def risk(
    coupon: float, yield_: float, periods: int, stub: float = 1.0
) -> tuple[float, float, float, float]:
    """Macaulay duration, modified duration, DV01 and convexity."""
    times, amounts = cash_flows(coupon, periods, stub)
    present = amounts * (1 + yield_ / 2) ** -times
    price = present.sum()
    macaulay = np.sum(times / 2 * present) / price
    modified = macaulay / (1 + yield_ / 2)
    dv01 = modified * price * 0.0001
    convexity = (
        np.sum(times * (times + 1) * present) / (4 * price) / (1 + yield_ / 2) ** 2
    )
    return macaulay, modified, dv01, convexity


@app.cell
def _():
    mo.md(r"""
    # Bond price and yield

    A bond is a loan that can be bought and sold. The issuer pays a fixed
    **coupon** at regular dates and repays the **face value** at **maturity**.
    This notebook uses a made-up **gilt** (a UK government bond), which pays its
    coupon twice a year, per £100 of face value.

    Move the sliders: every table and chart below updates.
    """)
    return


@app.cell
def _():
    coupon_slider = mo.ui.slider(
        start=0.0, stop=10.0, step=0.25, value=4.0, label="Coupon (% a year)"
    )
    years_slider = mo.ui.slider(
        start=1, stop=30, step=1, value=10, label="Years to maturity"
    )
    yield_slider = mo.ui.slider(
        start=0.0, stop=10.0, step=0.1, value=5.0, label="Yield (% a year)"
    )
    mo.vstack([coupon_slider, years_slider, yield_slider])
    return coupon_slider, years_slider, yield_slider


@app.cell
def _(coupon_slider, years_slider, yield_slider):
    coupon = coupon_slider.value / 100
    periods = 2 * years_slider.value
    y = yield_slider.value / 100
    return coupon, periods, y


@app.cell
def _():
    mo.md(r"""
    ## 1. What the bond pays

    Each coupon is half the annual rate, and the last payment also returns the
    £100 face value.
    """)
    return


@app.cell
def _(coupon, periods, y):
    _times, _amounts = cash_flows(coupon, periods)
    _present = _amounts * (1 + y / 2) ** -_times
    _fig, _ax = plt.subplots(figsize=(10, 4))
    _ax.bar(_times / 2, _amounts, width=0.35, label="Payment")
    _ax.bar(_times / 2, _present, width=0.2, label="Value today")
    _ax.set_yscale("symlog", linthresh=1)
    _ax.set_xlabel("Years from today")
    _ax.set_ylabel("£ per £100 (log scale above £1)")
    _ax.legend()
    _fig.tight_layout()
    _fig
    return


@app.cell
def _():
    mo.md(r"""
    ## 2. Discounting

    Money later is worth less than money now. With a yield $y$ compounded twice a
    year, a payment $i$ periods away is multiplied by $v^i$, where
    $v = 1/(1 + y/2)$. The price is the sum:

    $$P = \sum_{i=1}^{n} \frac{c}{2}\,100\,v^{i} + 100\,v^{n}$$

    where $c$ is the coupon rate and $n$ the number of coupons left.
    """)
    return


@app.cell
def _(coupon, periods, y):
    _times, _amounts = cash_flows(coupon, periods)
    _factors = (1 + y / 2) ** -_times
    _rows = [
        {
            "Years": f"{t / 2:g}",
            "Payment (£)": f"{a:.4f}",
            "Discount factor": f"{d:.6f}",
            "Value today (£)": f"{a * d:.4f}",
        }
        for t, a, d in zip(_times, _amounts, _factors)
    ]
    mo.vstack(
        [
            mo.ui.table(_rows, selection=None, pagination=True, page_size=8),
            mo.md(f"**Price: £{np.sum(_amounts * _factors):.4f}**"),
        ]
    )
    return


@app.cell
def _():
    mo.md(r"""
    ## 3. Price and yield

    The payments are fixed, so price and yield say the same thing in two ways.
    A yield above the coupon rate means a price below £100.
    """)
    return


@app.cell
def _(coupon, periods, y):
    _grid = np.linspace(0.0, 0.10, 101)
    _prices = [dirty_price(coupon, value, periods) for value in _grid]
    _fig, _ax = plt.subplots(figsize=(10, 4))
    _ax.plot(_grid * 100, _prices, linewidth=2)
    _ax.scatter([y * 100], [dirty_price(coupon, y, periods)], color="red", zorder=3)
    _ax.axhline(100, color="grey", linestyle="--", linewidth=1)
    _ax.set_xlabel("Yield (% a year)")
    _ax.set_ylabel("Price (£ per £100)")
    _ax.grid(True, alpha=0.3)
    _fig.tight_layout()
    _fig
    return


@app.cell
def _():
    mo.md(r"""
    Going the other way has no formula: try yields until the price matches.
    """)
    return


@app.cell
def _():
    price_input = mo.ui.number(
        start=20.0, stop=300.0, step=0.01, value=92.0, label="Price paid (£)"
    )
    price_input
    return (price_input,)


@app.cell
def _(coupon, periods, price_input):
    # The value is None while the box is empty
    if price_input.value is None:
        _text = "enter a price"
    else:
        try:
            _text = f"{yield_from_price(coupon, price_input.value, periods):.4%}"
        except ValueError:
            _text = "outside the range searched"
    mo.md(f"**Implied yield: {_text}**")
    return


@app.cell
def _():
    mo.md(r"""
    ## 4. Buying between coupon dates

    The buyer receives the whole of the next coupon, but the seller held the bond
    for part of the period. The buyer pays the seller that share, called
    **accrued interest**:

    $$\text{dirty price} = \text{clean price} + \text{accrued interest}$$

    The **clean** price is quoted; the **dirty** price is paid. Let $w$ be the
    time to the next coupon as a fraction of a period.
    """)
    return


@app.cell
def _():
    stub_slider = mo.ui.slider(
        start=0.05,
        stop=1.0,
        step=0.05,
        value=0.5,
        label="Fraction of a period to the next coupon (w)",
    )
    stub_slider
    return (stub_slider,)


@app.cell
def _(coupon, periods, stub_slider, y):
    _dirty = dirty_price(coupon, y, periods, stub_slider.value)
    _accrued = accrued_interest(coupon, stub_slider.value)
    mo.hstack(
        [
            mo.stat(f"£{_dirty:.4f}", label="Dirty price"),
            mo.stat(f"£{_accrued:.4f}", label="Accrued interest"),
            mo.stat(f"£{_dirty - _accrued:.4f}", label="Clean price"),
        ]
    )
    return


@app.cell
def _():
    mo.md(r"""
    ## 5. Compound or simple interest?

    For the part period, the gilt market uses compound interest, $v^{w}$. US
    Treasury auctions use simple interest, $1/(1 + wy/2)$. The same yield then
    gives two slightly different prices.
    """)
    return


@app.cell
def _(coupon, periods, stub_slider, y):
    _compound = dirty_price(coupon, y, periods, stub_slider.value)
    _simple = dirty_price(coupon, y, periods, stub_slider.value, simple=True)
    mo.hstack(
        [
            mo.stat(f"£{_compound:.4f}", label="Compound (gilt)"),
            mo.stat(f"£{_simple:.4f}", label="Simple (US auction)"),
            mo.stat(
                f"£{(_compound - _simple) * 100_000:,.0f}",
                label="Difference on £10 million",
            ),
        ]
    )
    return


@app.cell
def _():
    mo.md(r"""
    ## 6. Risk

    - **Macaulay duration** $D_{\text{mac}}$: the average time to the payments,
      weighted by their values today.
    - **Modified duration** $D_{\text{mod}} = D_{\text{mac}} / (1 + y/2)$: the
      fraction of the price lost per unit rise in yield.
    - **DV01**: the money lost for a one basis point (0.01 percentage point) rise.
    - **Convexity** $\mathcal{C}$: how much the price-yield line curves.

    Together they estimate a price change:

    $$\frac{\Delta P}{P} \approx -D_{\text{mod}}\,\Delta y
    + \tfrac{1}{2}\,\mathcal{C}\,(\Delta y)^2$$
    """)
    return


@app.cell
def _():
    shift_slider = mo.ui.slider(
        start=-300, stop=300, step=25, value=100, label="Yield move (basis points)"
    )
    shift_slider
    return (shift_slider,)


@app.cell
def _(coupon, periods, shift_slider, y):
    _macaulay, _modified, _dv01, _convexity = risk(coupon, y, periods)
    _move = shift_slider.value / 10_000
    _price = dirty_price(coupon, y, periods)
    _actual = dirty_price(coupon, y + _move, periods) - _price
    _first = -_modified * _move * _price
    _second = _first + 0.5 * _convexity * _move**2 * _price
    mo.vstack(
        [
            mo.hstack(
                [
                    mo.stat(f"{_macaulay:.3f}", label="Macaulay duration (years)"),
                    mo.stat(f"{_modified:.3f}", label="Modified duration"),
                    mo.stat(f"£{_dv01:.4f}", label="DV01 per £100"),
                    mo.stat(f"{_convexity:.2f}", label="Convexity"),
                ]
            ),
            mo.md(
                f"""
    | Price change for this move | £ per £100 |
    |---|---|
    | Actual | {_actual:+.4f} |
    | Duration only | {_first:+.4f} |
    | Duration and convexity | {_second:+.4f} |
    """
            ),
        ]
    )
    return


@app.cell
def _():
    mo.md(r"""
    ## 7. What yield cannot tell you

    Every payment above was discounted at **one** rate. In the market, money for
    six months and money for ten years cost different amounts. A yield converts a
    price into a comparable return and measures risk, but it cannot say whether
    the bond is cheap, because it comes from the bond's own price. That needs a
    **zero curve**, with a rate for each date, built from other bonds, and, for a
    company's bond, a **spread** on top for credit risk.
    """).callout(kind="info")
    return


if __name__ == "__main__":
    app.run()
