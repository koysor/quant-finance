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
def _():
    HORIZON = 1.0  # years
    STEPS = 252
    PATHS = 10_000
    SIGMA = 0.5  # volatility used in the exponential examples
    return HORIZON, PATHS, SIGMA, STEPS


@app.cell
def _(mo):
    mo.md(r"""
    # Martingales

    A **martingale** is a random process with no tendency to rise or fall: knowing
    everything that has happened so far, the best forecast of any future value is
    today's value. It is the mathematics of a fair game.

    Finance relies on it: a market offers no free money exactly when there is a
    way of assigning probabilities under which discounted prices are martingales.
    """)


@app.cell
def _(mo):
    mo.vstack(
        [
            mo.md(r"""
            ## 1. The definition
            """),
            mo.md(r"""
            **Notation**

            | Symbol | Meaning |
            |:---|:---|
            | $s$, $t$, $T$ | An earlier time, a later time and the final time (here 1 year) |
            | $M_t$ | The value of the process at time $t$ |
            | $\mathcal{F}_s$ | Everything known at time $s$ |
            | $\mathbb{E}[X]$ | Expectation: the long-run average of $X$ |
            | $\mathbb{E}[X \mid \mathcal{F}_s]$ | The average of $X$, given what is known at time $s$ |
            | $W_t$ | Brownian motion: a continuous random walk that starts at 0 |
            | $\exp(x)$ | $e$ (about 2.718) raised to the power $x$ |
            | $\sigma$ | Sigma: a volatility (here 0.5) |
            """).callout(kind="info"),
            mo.md(r"""
            $M_t$ is a martingale if, for all $s < t$,

            $$\mathbb{E}[M_t \mid \mathcal{F}_s] = M_s$$

            and $\mathbb{E}[|M_t|]$ is finite (the bars mean "size, ignoring the
            sign"). It is **not** enough for the average to be constant over time:
            the condition must hold from every situation you could find yourself in.

            Pick a process and a time $s$. One history is drawn up to $s$, followed
            by 10,000 possible futures.
            """),
        ]
    )


@app.cell
def _(mo):
    process_dropdown = mo.ui.dropdown(
        options=["W", "W² - t", "W²", "exp(σW - σ²t/2)", "exp(σW)"],
        value="W² - t",
        label="Process $M_t$",
    )
    start_slider = mo.ui.slider(0.1, 0.9, step=0.1, value=0.5, label="Time $s$")
    history_slider = mo.ui.slider(1, 50, step=1, value=3, label="History")
    mo.vstack([process_dropdown, start_slider, history_slider])
    return history_slider, process_dropdown, start_slider


@app.cell
def _(SIGMA, mo, np):
    def process_values(name, brownian, times):
        """Evaluate one of the example processes along Brownian paths.

        Parameters
        ----------
        name : str
            The process, as listed in the dropdown.
        brownian, times : numpy.ndarray
            Brownian motion and the times at which it was observed.

        Returns
        -------
        numpy.ndarray
            The process, with the shape of brownian.
        """
        processes = {
            "W": lambda w, t: w,
            "W² - t": lambda w, t: w**2 - t,
            "W²": lambda w, t: w**2,
            "exp(σW - σ²t/2)": lambda w, t: np.exp(SIGMA * w - SIGMA**2 * t / 2),
            "exp(σW)": lambda w, t: np.exp(SIGMA * w),
        }
        return processes[name](brownian, times)

    mo.show_code()
    return (process_values,)


@app.cell
def _(mo, np):
    def brownian_paths(steps, paths, time_step, seed):
        """Simulate Brownian paths that start at 0.

        Parameters
        ----------
        steps, paths : int
            Number of time steps and of paths.
        time_step : float
            Length of a step in years.
        seed : int
            Seed for the random numbers.

        Returns
        -------
        numpy.ndarray
            Shape (paths, steps + 1).
        """
        rng = np.random.default_rng(seed)
        increments = rng.normal(0.0, np.sqrt(time_step), (paths, steps))
        return np.hstack([np.zeros((paths, 1)), increments.cumsum(axis=1)])

    mo.show_code()
    return (brownian_paths,)


@app.cell
def _(
    HORIZON,
    PATHS,
    STEPS,
    brownian_paths,
    history_slider,
    np,
    plt,
    process_dropdown,
    process_values,
    start_slider,
):
    _time_step = HORIZON / STEPS
    _split = round(start_slider.value / _time_step)
    _times = np.linspace(0.0, HORIZON, STEPS + 1)
    _history = brownian_paths(_split, 1, _time_step, history_slider.value)[0]
    # Every future continues from where this one history ended
    _futures = _history[-1] + brownian_paths(
        STEPS - _split, PATHS, _time_step, seed=1_000
    )
    _past = process_values(process_dropdown.value, _history, _times[: _split + 1])
    _ahead = process_values(process_dropdown.value, _futures, _times[_split:])
    value_now = _past[-1]
    forecast = _ahead[:, -1].mean()
    _fig, _ax = plt.subplots(figsize=(10, 4.5))
    _ax.plot(_times[_split:], _ahead[:30].T, linewidth=0.7, alpha=0.4)
    _ax.plot(_times[: _split + 1], _past, color="black", label="History")
    _ax.plot(
        _times[_split:],
        _ahead.mean(axis=0),
        color="red",
        linewidth=2.5,
        label="Average of the futures",
    )
    _ax.axhline(value_now, color="black", linestyle="--", label="Value at time s")
    _ax.set(title="One history, many futures (30 shown)", xlabel="Time", ylabel="M")
    _ax.legend()
    _fig.tight_layout()
    _fig
    return forecast, value_now


@app.cell
def _(
    HORIZON,
    SIGMA,
    forecast,
    mo,
    np,
    process_dropdown,
    start_slider,
    value_now,
):
    _remaining = HORIZON - start_slider.value
    _name = process_dropdown.value
    theoretical_forecast = {
        "W": value_now,
        "W² - t": value_now,
        "W²": value_now + _remaining,
        "exp(σW - σ²t/2)": value_now,
        "exp(σW)": value_now * np.exp(SIGMA**2 * _remaining / 2),
    }[_name]
    _is_martingale = _name in ("W", "W² - t", "exp(σW - σ²t/2)")
    mo.md(
        f"Value at $s$: **{value_now:.3f}**. Average of $M_T$ over the futures: "
        f"**{forecast:.3f}**. Theory: {theoretical_forecast:.3f}. "
        f"So {_name} **{'is' if _is_martingale else 'is not'}** a martingale."
    )


@app.cell
def _(mo):
    mo.vstack(
        [
            mo.md(r"""
            ## 2. The quick test: no drift
            """),
            mo.md(r"""
            **Notation**

            | Symbol | Meaning |
            |:---|:---|
            | $dM$, $dt$, $dW$ | Very small changes in $M$, time and $W$ |
            """).callout(kind="info"),
            mo.md(r"""
            **Itô's lemma** (see the notebook of that name) splits a small change
            into a drift times $dt$ and a diffusion times $dW$. The $dW$ part is
            as likely to go either way, so a martingale has **zero drift**:

            | $M_t$ | $dM$ | Martingale? |
            |:---|:---|:---|
            | $W_t$ | $dW$ | Yes |
            | $W_t^2 - t$ | $2W\,dW$ | Yes |
            | $W_t^2$ | $dt + 2W\,dW$ | No, it drifts up |
            | $\exp(\sigma W_t - \frac{1}{2}\sigma^2 t)$ | $\sigma M\,dW$ | Yes |
            | $\exp(\sigma W_t)$ | $\frac{1}{2}\sigma^2 M\,dt + \sigma M\,dW$ | No, it drifts up |

            Strictly, zero drift guarantees only a "local" martingale. It is a true
            martingale when the diffusion does not grow too wildly, as here.
            """),
        ]
    )


@app.cell
def _(mo):
    mo.vstack(
        [
            mo.md(r"""
            ## 3. You cannot beat a fair game
            """),
            mo.md(r"""
            **Notation**

            | Symbol | Meaning |
            |:---|:---|
            | $H_i$ | The stake held during step $i$, chosen at the start of the step |
            | $\Delta W_i$ | The change in $W$ during step $i$ |
            | $G_n$ | Total gain after $n$ steps |
            | $\sum_{i=1}^{n}$ | Add up the terms for $i = 1$ to $n$ |
            """).callout(kind="info"),
            mo.md(r"""
            Bet on the changes of a Brownian motion. Your gain is

            $$G_n = \sum_{i=1}^{n} H_i\,\Delta W_i$$

            As long as $H_i$ uses only the past, $G_n$ is itself a martingale that
            starts at 0, so its average is 0 whatever rule you follow. (As the
            steps shrink, this sum becomes the Itô integral.) The last strategy
            cheats by looking one step ahead.
            """),
        ]
    )


@app.cell
def _(mo):
    strategy_dropdown = mo.ui.dropdown(
        options=[
            "Always hold 1",
            "Bet against the move so far",
            "Stop once ahead by 0.5",
            "Cheat: see the next move",
        ],
        value="Stop once ahead by 0.5",
        label="Strategy",
    )
    strategy_dropdown
    return (strategy_dropdown,)


@app.cell
def _(mo, np):
    def trading_gains(strategy, brownian):
        """Find the final gain of a betting rule on each Brownian path.

        Parameters
        ----------
        strategy : str
            The rule, as listed in the dropdown.
        brownian : numpy.ndarray
            Paths of shape (paths, steps + 1).

        Returns
        -------
        numpy.ndarray
            One gain per path.
        """
        changes = np.diff(brownian, axis=1)
        before = brownian[:, :-1]  # what is known when each stake is chosen
        if strategy == "Always hold 1":
            stakes = np.ones_like(changes)
        elif strategy == "Bet against the move so far":
            stakes = -before
        elif strategy == "Stop once ahead by 0.5":
            stakes = np.maximum.accumulate(before, axis=1) < 0.5
        else:
            stakes = np.sign(changes)
        return (stakes * changes).sum(axis=1)

    mo.show_code()
    return (trading_gains,)


@app.cell
def _(
    HORIZON,
    PATHS,
    STEPS,
    brownian_paths,
    np,
    plt,
    strategy_dropdown,
    trading_gains,
):
    _gains = trading_gains(
        strategy_dropdown.value,
        brownian_paths(STEPS, PATHS, HORIZON / STEPS, seed=7),
    )
    _fig, _ax = plt.subplots(figsize=(10, 4.5))
    _ax.hist(_gains, bins=80, color="skyblue", edgecolor="black")
    _ax.axvline(
        _gains.mean(),
        color="red",
        linewidth=2,
        label=f"Average gain {_gains.mean():.3f}",
    )
    _ax.axvline(
        np.median(_gains),
        color="black",
        linestyle="--",
        label=f"Median gain {np.median(_gains):.3f}",
    )
    _ax.set(
        title=f"{np.mean(_gains > 0):.0%} of paths finish ahead",
        xlabel="Final gain",
        ylabel="Number of paths",
    )
    _ax.legend()
    _fig.tight_layout()
    _fig


@app.cell
def _(mo):
    mo.md(r"""
    "Stop once ahead" wins on most paths, yet its average is still close to 0: the
    paths that never get ahead lose enough to cancel the many small wins.
    """).callout(kind="info")


@app.cell
def _(mo):
    mo.vstack(
        [
            mo.md(r"""
            ## 4. Discounted share prices
            """),
            mo.md(r"""
            **Notation**

            | Symbol | Meaning |
            |:---|:---|
            | $S_t$, $S_0$ | Share price at time $t$ and today |
            | $\mu$ | Mu: the expected growth rate of the share per year |
            | $r$ | Risk-free rate per year |
            | $e^{-rt} S_t$ | The share price discounted back to today |
            | $\mathbb{P}$ | The real-world measure: actual probabilities |
            | $\mathbb{Q}$ | The risk-neutral measure: probabilities under which the share grows at $r$ |
            """).callout(kind="info"),
            mo.md(r"""
            Under geometric Brownian motion the discounted price is
            $S_0 \exp\left( (\text{growth} - r - \frac{1}{2}\sigma^2) t + \sigma W_t \right)$,
            where the growth rate is $\mu$ under $\mathbb{P}$ and $r$ under
            $\mathbb{Q}$. Its average is $S_0 e^{(\text{growth} - r) t}$, so it is a
            martingale under $\mathbb{Q}$, and under $\mathbb{P}$ only if $\mu = r$.
            Here $S_0 = 100$ and $\sigma = 0.5$.
            """),
        ]
    )


@app.cell
def _(mo):
    drift_slider = mo.ui.slider(
        -0.1, 0.25, step=0.01, value=0.12, label=r"Growth $\mu$"
    )
    rate_slider = mo.ui.slider(
        0.0, 0.1, step=0.01, value=0.04, label=r"Risk-free rate $r$"
    )
    mo.vstack([drift_slider, rate_slider])
    return drift_slider, rate_slider


@app.cell
def _(
    HORIZON,
    PATHS,
    SIGMA,
    STEPS,
    brownian_paths,
    drift_slider,
    np,
    plt,
    rate_slider,
):
    _times = np.linspace(0.0, HORIZON, STEPS + 1)
    _brownian = brownian_paths(STEPS, PATHS, HORIZON / STEPS, seed=42)
    _fig, _ax = plt.subplots(figsize=(10, 4.5))
    for _growth, _colour, _label in (
        (drift_slider.value, "tab:red", "Real world (growth μ)"),
        (rate_slider.value, "tab:blue", "Risk-neutral (growth r)"),
    ):
        _excess = _growth - rate_slider.value - SIGMA**2 / 2
        _discounted = 100 * np.exp(_excess * _times + SIGMA * _brownian)
        _ax.plot(_times, _discounted.mean(axis=0), color=_colour, label=_label)
    _ax.axhline(100, color="black", linestyle="--", label="Price today")
    _ax.set(
        title="Average discounted share price over 10,000 paths",
        xlabel="Time",
        ylabel="Price",
    )
    _ax.legend()
    _fig.tight_layout()
    _fig


@app.cell
def _(mo):
    mo.md(r"""
    ## Predict, then reveal

    **Raise $\mu$ by 0.05.** What happens to the expected discounted share price
    at time $T$, in the real world and in the risk-neutral one? Decide, then open
    the answer.
    """)


@app.cell
def _(HORIZON, drift_slider, mo, np, rate_slider):
    _mu = drift_slider.value
    _now = 100 * np.exp((_mu - rate_slider.value) * HORIZON)
    _later = 100 * np.exp((_mu + 0.05 - rate_slider.value) * HORIZON)
    mo.accordion(
        {
            "Show the answer": mo.md(
                rf"""
                **Real world:** it rises, from {_now:.2f} to {_later:.2f}.

                **Risk-neutral:** it stays at 100.00, today's price, because $\mu$
                does not appear under $\mathbb{{Q}}$. That is what being a
                martingale means here, and why option prices do not depend on
                $\mu$.
                """
            )
        }
    )


@app.cell
def _(mo):
    mo.md(r"""
    ## Summary

    - A martingale's best forecast, given everything known now, is its value now.
    - By Itô's lemma, such a process has no drift.
    - Betting on a martingale with stakes chosen from the past cannot change your
      average gain, only the shape of the outcomes.
    - Discounted prices are martingales under the risk-neutral measure
      $\mathbb{Q}$, which is why an option's price is a discounted expectation.
    """).callout(kind="info")


if __name__ == "__main__":
    app.run()
