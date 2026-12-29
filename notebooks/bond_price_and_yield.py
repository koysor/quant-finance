# /// script
# requires-python = ">=3.14"
# dependencies = ["marimo", "matplotlib", "numpy", "plotly", "scipy"]
# ///

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="full")

with app.setup:
    import marimo as mo
    import matplotlib.pyplot as plt
    import numpy as np
    import plotly.graph_objects as go
    from scipy.optimize import brentq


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


@app.cell
def _():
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

    mo.show_code()
    return (cash_flows,)


@app.cell
def _(cash_flows, coupon, periods, y):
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


@app.cell
def _():
    mo.vstack(
        [
            mo.md(r"""
            ## 2. Discounting
            """),
            mo.md(r"""
            **Notation**

            | Symbol | Meaning |
            |:---|:---|
            | $P$ | The bond's price: what its payments are worth today, per £100 |
            | $y$ | Yield, as a decimal (0.05 is 5% a year) |
            | $c$ | Coupon rate, as a decimal |
            | $n$ | Number of coupons left |
            | $i$ | Which payment: 1 for the first, 2 for the second, and so on |
            | $v$ | Discount factor for one six-month period: the value today of £1 paid then |
            | $\sum_{i=1}^{n}$ | "Sum" (capital sigma): add the term for every $i$ from 1 to $n$ |
            """).callout(kind="info"),
            mo.md(r"""
            Money later is worth less than money now. With a yield $y$ compounded twice a
            year, a payment $i$ periods away is multiplied by $v^i$, where
            $v = 1/(1 + y/2)$. The price is the sum:

            $$P = \sum_{i=1}^{n} \frac{c}{2}\,100\,v^{i} + 100\,v^{n}$$

            This is the price on a coupon date. The function below is called
            `dirty_price` and also handles other dates: section 4 explains both.
            """),
        ]
    )


@app.cell
def _(cash_flows):
    def dirty_price(
        coupon: float,
        yield_: float,
        periods: int,
        stub: float = 1.0,
        simple: bool = False,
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

    mo.show_code()
    return (dirty_price,)


@app.cell
def _(cash_flows, coupon, periods, y):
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


@app.cell
def _():
    mo.md(r"""
    ## 3. Price and yield

    The payments are fixed, so price and yield say the same thing in two ways.
    A yield above the coupon rate means a price below £100.
    """)


@app.cell
def _(coupon, dirty_price, periods, y):
    _grid = np.linspace(0.0, 0.10, 101)
    _prices = [dirty_price(coupon, value, periods) for value in _grid]
    _fig = go.Figure(
        [
            go.Scatter(x=_grid * 100, y=_prices, mode="lines", name="Price"),
            go.Scatter(
                x=[y * 100],
                y=[dirty_price(coupon, y, periods)],
                mode="markers",
                marker={"color": "red", "size": 10},
                name="Chosen yield",
            ),
        ]
    )
    _fig.add_hline(y=100, line_dash="dash", line_color="grey", line_width=1)
    _fig.update_traces(hovertemplate="Yield %{x:.2f}%<br>Price £%{y:.4f}")
    _fig.update_layout(
        xaxis_title="Yield (% a year)",
        yaxis_title="Price (£ per £100)",
        height=400,
        margin={"l": 0, "r": 0, "t": 20, "b": 0},
        showlegend=False,
    )
    _fig


@app.cell
def _():
    mo.md(r"""
    Going the other way, from a price to its yield, has no formula: try yields
    until the price matches. Type a price paid on a coupon date.
    """)


@app.cell
def _(accrued_interest, dirty_price):
    def yield_from_price(
        coupon: float, clean: float, periods: int, stub: float = 1.0
    ) -> float:
        """The yield at which the bond has the given clean price.

        On a coupon date (``stub`` of 1) there is no accrued interest, so the
        clean price is simply the price paid. Section 4 covers other dates.
        """
        target = clean + accrued_interest(coupon, stub)
        return brentq(
            lambda y: dirty_price(coupon, y, periods, stub) - target, -0.5, 2.0
        )

    mo.show_code()
    return (yield_from_price,)


@app.cell
def _():
    price_input = mo.ui.number(
        start=20.0, stop=300.0, step=0.01, value=92.0, label="Price paid (£)"
    )
    price_input
    return (price_input,)


@app.cell
def _(coupon, periods, price_input, yield_from_price):
    # The value is None while the box is empty
    if price_input.value is None:
        _text = "enter a price"
    else:
        try:
            _text = f"{yield_from_price(coupon, price_input.value, periods):.4%}"
        except ValueError:
            _text = "outside the range searched"
    mo.md(f"**Implied yield: {_text}**")


@app.cell
def _():
    mo.vstack(
        [
            mo.md(r"""
            ## 4. Buying between coupon dates

            The buyer receives the whole of the next coupon, but the seller held the bond
            for part of the period. The buyer pays the seller that share, called
            **accrued interest**.
            """),
            mo.md(r"""
            **Notation**

            | Symbol | Meaning |
            |:---|:---|
            | $w$ | Time to the next coupon, as a fraction of a six-month period |
            """).callout(kind="info"),
            mo.md(r"""
            The price the buyer pays is the **dirty** price. The price quoted on
            screens is the **clean** price, which leaves out the accrued interest:

            $$\text{dirty price} = \text{clean price} + \text{accrued interest}$$

            The seller has held the bond for $1 - w$ of the period, so is owed that
            share of the coupon. (In the last seven business days before a coupon, a
            real gilt trades **ex-dividend**: the seller keeps the coupon and accrued
            interest is negative. This notebook leaves that out.)
            """),
        ]
    )


@app.cell
def _():
    def accrued_interest(coupon: float, stub: float) -> float:
        """Share of the next coupon earned by the seller."""
        return (1 - stub) * 100 * coupon / 2

    mo.show_code()
    return (accrued_interest,)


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
def _(accrued_interest, coupon, dirty_price, periods, stub_slider, y):
    _dirty = dirty_price(coupon, y, periods, stub_slider.value)
    _accrued = accrued_interest(coupon, stub_slider.value)
    mo.hstack(
        [
            mo.stat(f"£{_dirty:.4f}", label="Dirty price"),
            mo.stat(f"£{_accrued:.4f}", label="Accrued interest"),
            mo.stat(f"£{_dirty - _accrued:.4f}", label="Clean price"),
        ]
    )


@app.cell
def _():
    mo.md(r"""
    ## 5. Compound or simple interest?

    For the part period, the gilt market uses compound interest, $v^{w}$. US
    Treasury auctions use simple interest, $1/(1 + wy/2)$. The same yield then
    gives two slightly different prices.
    """)


@app.cell
def _(coupon, dirty_price, periods, stub_slider, y):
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


@app.cell
def _():
    mo.vstack(
        [
            mo.md(r"""
            ## 6. Risk
            """),
            mo.md(r"""
            **Notation**

            | Symbol | Meaning |
            |:---|:---|
            | $D_{\text{mac}}$, $D_{\text{mod}}$ | Macaulay and modified duration |
            | DV01 | Money lost for a one basis point rise in yield |
            | $\mathcal{C}$ | Convexity |
            | $\Delta P$, $\Delta y$ | A change in price and in yield ($\Delta$, capital delta, means "change in") |
            | $\approx$ | Is approximately equal to |
            """).callout(kind="info"),
            mo.md(r"""
            - **Macaulay duration** $D_{\text{mac}}$: the average time to the payments,
              weighted by their values today.
            - **Modified duration** $D_{\text{mod}} = D_{\text{mac}} / (1 + y/2)$: the
              fraction of the price lost per unit rise in yield.
            - **DV01**: the money lost for a one basis point (0.01 percentage point) rise.
            - **Convexity** $\mathcal{C}$: how much the price-yield line curves.

            Together they estimate a price change:

            $$\frac{\Delta P}{P} \approx -D_{\text{mod}}\,\Delta y + \tfrac{1}{2}\,\mathcal{C}\,(\Delta y)^2$$
            """),
        ]
    )


@app.cell
def _(cash_flows):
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

    mo.show_code()
    return (risk,)


@app.cell
def _():
    shift_slider = mo.ui.slider(
        start=-300, stop=300, step=25, value=100, label="Yield move (basis points)"
    )
    shift_slider
    return (shift_slider,)


@app.cell
def _(coupon, dirty_price, periods, risk, shift_slider, y):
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


@app.cell
def _():
    mo.md(r"""
    ## Predict, then reveal

    Suppose the yield moves by one percentage point. Which changes the price by
    more: a **fall** in yield or a **rise**? Decide before opening the answer.
    """)


@app.cell
def _(coupon, dirty_price, periods, y):
    _now = dirty_price(coupon, y, periods)
    _fall = dirty_price(coupon, y - 0.01, periods) - _now
    _rise = dirty_price(coupon, y + 0.01, periods) - _now
    mo.accordion(
        {
            "Show the answer": mo.md(
                rf"""
                The **fall**. From a yield of {y:.2%}, a fall of one point raises the price
                by £{_fall:.4f}, but a rise of one point lowers it by only £{-_rise:.4f}.

                The price-yield line curves: this is **convexity**. It helps the holder of
                the bond, who gains more when yields fall than is lost when they rise by the
                same amount.
                """
            )
        }
    )


@app.cell
def _():
    mo.md(r"""
    ## What yield cannot tell you

    Every payment above was discounted at **one** rate. In the market, money for
    six months and money for ten years cost different amounts. A yield converts a
    price into a comparable return and measures risk, but it cannot say whether
    the bond is cheap, because it comes from the bond's own price. That needs a
    **zero curve**, with a rate for each date, built from other bonds, and, for a
    company's bond, a **spread** on top for credit risk. The notebook
    **Zero curves and credit spreads** takes this up.
    """).callout(kind="info")


if __name__ == "__main__":
    app.run()
