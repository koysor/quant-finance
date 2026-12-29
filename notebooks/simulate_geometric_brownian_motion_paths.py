import marimo

__generated_with = "0.26.1"
app = marimo.App(width="full")


@app.cell
def _():
    import marimo as mo
    import matplotlib.pyplot as plt
    import numpy as np
    from scipy.stats import norm

    return mo, norm, np, plt


@app.cell
def _(mo):
    mo.md(r"""
    # Simulating Geometric Brownian Motion

    A share price moves at random, usually with an upward trend, and it never falls
    below zero. **Geometric Brownian Motion** (GBM) is the simplest model with those
    properties, and the one behind the Black-Scholes option pricing formula. Here we
    simulate many possible futures and compare them with what theory predicts. (For
    where the formula comes from, see the notebook **Asset Returns: From Random Walk
    to Geometric Brownian Motion**.)
    """)


@app.cell
def _(mo):
    mo.vstack(
        [
            mo.md(r"""
            ## 1. The model
            """),
            mo.md(r"""
            **Notation**

            | Symbol | Meaning |
            |:---|:---|
            | $S_t$ | Share price at time $t$; $S_0$ is the starting price |
            | $\mu$ | Mu: the drift, the expected annual growth rate |
            | $\sigma$ | Sigma: the volatility, the annual standard deviation of returns |
            | $T$ | Total time simulated, in years |
            | $dt$ | Length of one time step, in years |
            | $Z_t$ | A random draw from the standard Normal distribution (mean 0, standard deviation 1), independent at each step |
            | $\exp(x)$ | $e$ (about 2.718) raised to the power $x$ |
            """).callout(kind="info"),
            mo.md(r"""
            Split the time from 0 to $T$ into steps of length $dt$. At each step the
            price is multiplied by a random growth factor:

            $$S_t = S_{t-dt} \exp \left( \left( \mu - \frac{\sigma^2}{2} \right) dt + \sigma \sqrt{dt} Z_t \right)$$

            The first part, with $\mu$, is the steady trend. The second, with $Z_t$, is
            the random shock. Because $\exp$ is always positive, the price stays
            positive.

            The function below does this for many paths at once.
            `rng.standard_normal((n_steps, n_paths))` draws one $Z_t$ for every step
            of every path.
            """),
        ]
    )


@app.cell
def _(mo, np):
    def simulate_gbm(
        S0: float,
        mu: float,
        sigma: float,
        T: float,
        dt: float,
        n_paths: int,
        seed: int,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Simulate Geometric Brownian Motion paths.

        Parameters
        ----------
        S0 : float
            Starting price.
        mu : float
            Drift, the expected annual growth rate.
        sigma : float
            Annual volatility.
        T : float
            Total time in years.
        dt : float
            Length of one time step in years.
        n_paths : int
            Number of paths.
        seed : int
            Seed for the random numbers.

        Returns
        -------
        tuple of numpy.ndarray
            The time points, and the prices with shape (n_steps + 1, n_paths).
        """
        n_steps = round(T / dt)
        t = np.linspace(0, T, n_steps + 1)
        paths = np.zeros((n_steps + 1, n_paths))
        paths[0] = S0

        # All the random shocks at once: one for each step of each path
        rng = np.random.default_rng(seed)
        Z = rng.standard_normal((n_steps, n_paths))

        for i in range(1, n_steps + 1):
            paths[i] = paths[i - 1] * np.exp(
                (mu - 0.5 * sigma**2) * dt + sigma * np.sqrt(dt) * Z[i - 1]
            )
        return t, paths

    mo.show_code()
    return (simulate_gbm,)


@app.cell
def _(mo):
    mo.md(r"""
    ## 2. Run the simulation

    Choose the inputs. Each run simulates 2,000 paths of a share starting at 100,
    with one step for each of the 252 trading days in a year. The same random seed
    gives the same paths; change it to see a different set.
    """)


@app.cell
def _(mo):
    mu_slider = mo.ui.slider(
        start=-0.2, stop=0.4, step=0.01, value=0.1, label=r"Drift $\mu$"
    )
    sigma_slider = mo.ui.slider(
        start=0.05, stop=0.6, step=0.01, value=0.2, label=r"Volatility $\sigma$"
    )
    years_slider = mo.ui.slider(start=1, stop=5, step=1, value=1, label="Years $T$")
    seed_input = mo.ui.number(
        start=0, stop=10_000, step=1, value=42, label="Random seed"
    )
    mo.vstack([mu_slider, sigma_slider, years_slider, seed_input])
    return mu_slider, seed_input, sigma_slider, years_slider


@app.cell
def _(mo, mu_slider, np, seed_input, sigma_slider, simulate_gbm, years_slider):
    S0 = 100  # Starting price
    mu = mu_slider.value  # Annual drift
    sigma = sigma_slider.value  # Annual volatility
    T = float(years_slider.value)  # Time in years
    dt = 1 / 252  # One trading day
    n_paths = 2_000

    # The box is None while empty
    seed = 42 if seed_input.value is None else int(seed_input.value)
    t, paths = simulate_gbm(S0, mu, sigma, T, dt, n_paths, seed)

    mo.show_code()
    return S0, T, mu, n_paths, paths, sigma, t


@app.cell
def _(mo):
    mo.md(r"""
    ## 3. The paths

    A **percentile** is the value that a given percentage of paths fall below: the
    50th percentile is the median, the middle path. The **expected value** is the
    average over all possible futures, $S_0 e^{\mu t}$ (where $e^x$ means the same
    as $\exp(x)$).
    """)


@app.cell
def _(S0, T, mu, n_paths, np, paths, plt, t):
    _fig, _axes = plt.subplots(2, 2, figsize=(12, 10))
    _all, _sample, _final, _bands = _axes.flat
    final_prices = paths[-1, :]

    _all.plot(t, paths[:, :200], alpha=0.2, linewidth=0.5)
    _all.set_title(f"200 of the {n_paths:,} paths")

    _sample.plot(t, paths[:, :20], alpha=0.6, linewidth=1)
    _sample.plot(t, paths.mean(axis=1), "r-", linewidth=2, label="Mean of all paths")
    _sample.plot(t, S0 * np.exp(mu * t), "k--", linewidth=2, label="Expected value")
    _sample.set_title("20 paths, the mean and the expected value")
    _sample.legend()

    _final.hist(final_prices, bins=50, density=True, alpha=0.7, edgecolor="black")
    _final.axvline(
        final_prices.mean(),
        color="r",
        linestyle="--",
        label=f"Mean: {final_prices.mean():.2f}",
    )
    _final.axvline(
        np.median(final_prices),
        color="g",
        linestyle="--",
        label=f"Median: {np.median(final_prices):.2f}",
    )
    _final.set_title(f"Final prices after {T:g} year(s)")
    _final.set_xlabel("Final price")
    _final.set_ylabel("Density")
    _final.legend()

    for _p in [5, 25, 50, 75, 95]:
        _style = "b-" if _p == 50 else "--"
        _bands.plot(
            t, np.percentile(paths, _p, axis=1), _style, label=f"{_p}th percentile"
        )
    _bands.fill_between(
        t,
        np.percentile(paths, 5, axis=1),
        np.percentile(paths, 95, axis=1),
        alpha=0.2,
        color="blue",
    )
    _bands.set_title("Where most paths lie (5th to 95th percentile)")
    _bands.legend(loc="upper left")

    for _ax in (_all, _sample, _bands):
        _ax.set_xlabel("Time (years)")
        _ax.set_ylabel("Price")
    for _ax in _axes.flat:
        _ax.grid(True, alpha=0.3)
    _fig.tight_layout()
    _fig
    return (final_prices,)


@app.cell
def _(mo):
    mo.md(r"""
    ## 4. Simulation against theory

    The final prices of GBM follow a **lognormal** distribution (their logarithm is
    Normal), so we know the exact answers and can check the simulation against them.
    """)


@app.cell
def _(S0, T, final_prices, mo, mu, norm, np, sigma):
    _rows = [
        ("Mean final price", final_prices.mean(), S0 * np.exp(mu * T)),
        (
            "Median final price",
            np.median(final_prices),
            S0 * np.exp((mu - sigma**2 / 2) * T),
        ),
    ]
    _below = norm.cdf(-(mu - sigma**2 / 2) * np.sqrt(T) / sigma)
    _table = "| | Simulation | Theory |\n|:---|---:|---:|\n"
    _table += "".join(f"| {n} | {s:.2f} | {x:.2f} |\n" for n, s, x in _rows)
    _table += (
        f"| Chance of ending below {S0} | "
        f"{np.mean(final_prices < S0):.1%} | {_below:.1%} |\n"
    )
    mo.md(
        _table + f"\nIn the simulation, 90% of paths end between "
        f"**{np.percentile(final_prices, 5):.2f}** and "
        f"**{np.percentile(final_prices, 95):.2f}**."
    )


@app.cell
def _(mo):
    mo.md(r"""
    ## Predict, then reveal

    Suppose the volatility **doubles** and the drift stays the same. What happens to
    the expected final price, and to the median final price? Decide before opening
    the answer.
    """)


@app.cell
def _(S0, T, mo, mu, np, sigma):
    _mean = S0 * np.exp(mu * T)
    _median = S0 * np.exp((mu - sigma**2 / 2) * T)
    _median_double = S0 * np.exp((mu - (2 * sigma) ** 2 / 2) * T)
    mo.accordion(
        {
            "Show the answer": mo.md(
                rf"""
                The **expected price stays the same** at {_mean:.2f}, because
                $S_0 e^{{\mu T}}$ does not involve $\sigma$. The **median falls**, from
                {_median:.2f} to {_median_double:.2f}, because it is
                $S_0 e^{{(\mu - \sigma^2/2) T}}$.

                With more volatility, a few paths rise a very long way and hold up the
                average, while the typical path does worse.
                """
            )
        }
    )


@app.cell
def _(mo):
    mo.md(r"""
    ## Summary

    - Each step multiplies the price by an exponential, so the price stays positive.
    - The expected price grows as $S_0 e^{\mu T}$, whatever the volatility.
    - The median grows at a lower rate, as $S_0 e^{(\mu - \sigma^2/2) T}$: the
      typical path does worse than the average one.
    - A simulation only approximates these values: try another seed to see how much
      it varies.
    """).callout(kind="info")


if __name__ == "__main__":
    app.run()
