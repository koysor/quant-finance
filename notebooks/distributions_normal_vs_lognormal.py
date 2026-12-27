import marimo

__generated_with = "0.26.1"
app = marimo.App(width="full")


@app.cell
def _():
    import marimo as mo
    import matplotlib.pyplot as plt
    import numpy as np

    return mo, np, plt


@app.cell
def _(mo):
    mo.md(r"""
    # Normal and lognormal distributions

    Models of asset **returns** often use the Normal distribution, which allows
    negative values. Models of asset **prices** often use the lognormal, which does
    not: a share price cannot fall below zero. This notebook shows how the two are
    related.
    """)


@app.cell
def _(mo):
    mo.vstack(
        [
            mo.md(r"""
            ## 1. The Normal distribution
            """),
            mo.md(r"""
            **Notation**

            | Symbol | Meaning |
            |:---|:---|
            | $\mu$ | Mu: the mean (average) of the Normal distribution |
            | $\sigma$ | Sigma: its standard deviation, the typical distance from the mean |
            """).callout(kind="info"),
            mo.md(r"""
            The Normal distribution is a symmetric, bell-shaped curve. Two numbers
            describe it: $\mu$ says where the middle is, and $\sigma$ how widely the
            values are spread. Choose them here.
            """),
        ]
    )


@app.cell
def _(mo):
    mean_slider = mo.ui.slider(
        start=-2.0, stop=2.0, step=0.1, value=0.0, label=r"Mean $\mu$"
    )
    std_dev_slider = mo.ui.slider(
        start=0.1, stop=1.5, step=0.1, value=0.5, label=r"Standard deviation $\sigma$"
    )
    mo.vstack([mean_slider, std_dev_slider])
    return mean_slider, std_dev_slider


@app.cell
def _(mean_slider, std_dev_slider):
    mean = mean_slider.value
    standard_deviation = std_dev_slider.value
    return mean, standard_deviation


@app.cell
def _(mo):
    mo.md(r"""
    NumPy's `normal` method draws random numbers from this distribution: `loc` is
    $\mu$ and `scale` is $\sigma$. The **seed** (42) fixes the random numbers, so
    you get the same sample every time.
    """)


@app.cell
def _(mean, mo, np, standard_deviation):
    normal_data = np.random.default_rng(42).normal(
        loc=mean, scale=standard_deviation, size=1_000
    )

    mo.show_code()
    return (normal_data,)


@app.cell
def _(mo):
    mo.vstack(
        [
            mo.md(r"""
            ## 2. The lognormal distribution
            """),
            mo.md(r"""
            **Notation**

            | Symbol | Meaning |
            |:---|:---|
            | $X$ | A random number from the Normal distribution above |
            | $e^X$ | $e$ (about 2.718) raised to the power $X$ |
            """).callout(kind="info"),
            mo.md(r"""
            Raise $e$ to the power of a Normal number and you get a **lognormal** number,
            $e^X$. It is always positive. The name means that its logarithm is Normal.

            NumPy's `lognormal` method does this in one step. Note that its `mean` and
            `sigma` are $\mu$ and $\sigma$ of $X$, **not** the mean and standard
            deviation of the lognormal values themselves. With the same seed, each value
            below is $e$ raised to the matching value above.
            """),
        ]
    )


@app.cell
def _(mean, mo, np, standard_deviation):
    lognormal_data = np.random.default_rng(42).lognormal(
        mean=mean, sigma=standard_deviation, size=1_000
    )

    mo.show_code()
    return (lognormal_data,)


@app.cell
def _(mo):
    mo.md(r"""
    ## 3. Side by side

    Each chart sorts the 1,000 values into bars. The **median** is the middle value:
    half the sample is below it.
    """)


@app.cell
def _(mo):
    bins_slider = mo.ui.slider(
        start=5, stop=100, step=1, value=30, label="Number of bars"
    )
    bins_slider
    return (bins_slider,)


@app.cell
def _(bins_slider, lognormal_data, normal_data, np, plt):
    _fig, _axes = plt.subplots(1, 2, figsize=(12, 5))
    for _ax, _data, _colour, _title in (
        (_axes[0], normal_data, "skyblue", "Normal"),
        (_axes[1], lognormal_data, "lightgreen", "Lognormal"),
    ):
        _ax.hist(_data, bins=bins_slider.value, color=_colour, edgecolor="black")
        _ax.axvline(
            _data.mean(), color="red", linewidth=2, label=f"Mean {_data.mean():.2f}"
        )
        _ax.axvline(
            np.median(_data),
            color="black",
            linestyle="--",
            linewidth=2,
            label=f"Median {np.median(_data):.2f}",
        )
        _ax.set(title=_title, xlabel="Value", ylabel="Number of values")
        _ax.legend()
    _fig.tight_layout()
    _fig


@app.cell
def _(mo):
    mo.md(r"""
    ## Predict, then reveal

    Keep $\mu$ where it is and **increase $\sigma$**. In the lognormal distribution,
    what happens to the median and to the mean? Decide, then move the slider or open
    the answer.
    """)


@app.cell
def _(mean, mo, np, standard_deviation):
    _wider = standard_deviation + 0.5
    mo.accordion(
        {
            "Show the answer": mo.md(
                rf"""
                In theory the **median stays the same** and the **mean rises**. The median
                is $e^\mu$, which does not involve $\sigma$: here {np.exp(mean):.3f}. The
                mean is $e^{{\mu + \sigma^2/2}}$:
                {np.exp(mean + standard_deviation**2 / 2):.3f} now, and
                {np.exp(mean + _wider**2 / 2):.3f} with $\sigma$ = {_wider:.1f}.

                A wider spread adds a long tail of very large values. They pull the average
                up without moving the middle. The chart shows a sample of 1,000 values,
                so its figures are close to these but not exactly equal.
                """
            )
        }
    )


@app.cell
def _(mo):
    mo.md(r"""
    ## Summary

    - The Normal distribution is symmetric, and its mean and median are the same.
    - A lognormal value is $e^X$ for a Normal $X$: it is always positive, and skewed
      to the right (a long tail of large values).
    - The lognormal median is $e^{\mu}$, but its mean is $e^{\mu + \sigma^2/2}$, so
      more spread raises the average without moving the middle.
    """).callout(kind="info")


if __name__ == "__main__":
    app.run()
