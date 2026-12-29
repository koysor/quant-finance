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
    # Trinomial walk

    A random walk that can do **three** things at each step: move up, stay where it
    is, or move down. It is a simple model of a price that does not have to change,
    and it is the idea behind trinomial trees for pricing options.

    You will see where the walk tends to end up, how it becomes a bell curve after
    many steps, and how to choose its steps so that it prices an option.
    """)


@app.cell
def _(mo):
    mo.vstack(
        [
            mo.md(r"""
            ## 1. One step
            """),
            mo.md(r"""
            **Notation**

            | Symbol | Meaning |
            |:---|:---|
            | $X_i$ | The move at step $i$: $+1$, $0$ or $-1$ |
            | $p_u$, $p_m$, $p_d$ | Probabilities of moving up, staying (middle) and moving down |
            | $\mathbb{E}[\cdot]$ | Expectation: the long-run average |
            | $\operatorname{Var}(\cdot)$ | Variance: the average squared distance from the mean |
            """).callout(kind="info"),
            mo.md(r"""
            The three probabilities add up to 1, so $p_m = 1 - p_u - p_d$. Every
            step is independent of the others, and

            $$\mathbb{E}[X_i] = p_u - p_d, \qquad
            \operatorname{Var}(X_i) = p_u + p_d - (p_u - p_d)^2$$

            Choose the chances of moving up and down, and the number of steps.
            """),
        ]
    )


@app.cell
def _(mo):
    # Capped at 0.45 each, so that staying put always has a chance of at least 0.1
    up_probability_slider = mo.ui.slider(
        0.05, 0.45, step=0.05, value=0.3, label=r"Up probability $p_u$"
    )
    down_probability_slider = mo.ui.slider(
        0.05, 0.45, step=0.05, value=0.25, label=r"Down probability $p_d$"
    )
    steps_slider = mo.ui.slider(1, 500, step=1, value=100, label="Number of steps")
    mo.vstack([up_probability_slider, down_probability_slider, steps_slider])
    return down_probability_slider, steps_slider, up_probability_slider


@app.cell
def _(down_probability_slider, mo, steps_slider, up_probability_slider):
    p_up = up_probability_slider.value
    p_down = down_probability_slider.value
    step_count = steps_slider.value
    mo.md(f"Probability of staying, $p_m$ = **{1 - p_up - p_down:.2f}**")
    return p_down, p_up, step_count


@app.cell
def _(mo):
    mo.vstack(
        [
            mo.md(r"""
            ## 2. Many steps
            """),
            mo.md(r"""
            **Notation**

            | Symbol | Meaning |
            |:---|:---|
            | $n$ | Number of steps |
            | $x_n$ | Position after $n$ steps, starting from 0 |
            | $\sum_{i=1}^{n}$ | Add up the terms for $i = 1$ to $n$ |
            """).callout(kind="info"),
            mo.md(r"""
            The position is the sum of the moves, $x_n = \sum_{i=1}^{n} X_i$.
            Because the moves are independent, their means and variances add:

            $$\mathbb{E}[x_n] = n (p_u - p_d), \qquad
            \operatorname{Var}(x_n) = n \left[ p_u + p_d - (p_u - p_d)^2 \right]$$

            The average position grows like $n$, but the typical spread around it
            grows only like the square root of $n$.
            """),
        ]
    )


@app.cell
def _(mo, np):
    def simulate_walk(up_probability, down_probability, steps, paths, seed=42):
        """Simulate trinomial random walks that start at 0.

        Parameters
        ----------
        up_probability, down_probability : float
            Chance of moving up or down by 1 at each step.
        steps, paths : int
            Number of steps in each walk, and number of walks.
        seed : int
            Seed for the random numbers.

        Returns
        -------
        numpy.ndarray
            Positions, of shape (paths, steps + 1).
        """
        uniforms = np.random.default_rng(seed).random((paths, steps))
        moves = np.where(uniforms < up_probability, 1, 0)
        moves[uniforms >= 1 - down_probability] = -1
        start = np.zeros((paths, 1), dtype=int)
        return np.hstack([start, moves.cumsum(axis=1)])

    mo.show_code()
    return (simulate_walk,)


@app.cell
def _(np, p_down, p_up, plt, simulate_walk, step_count):
    walk_paths = simulate_walk(p_up, p_down, step_count, paths=2_000)
    _steps = np.arange(step_count + 1)
    _mean = _steps * (p_up - p_down)
    _spread = np.sqrt(_steps * (p_up + p_down - (p_up - p_down) ** 2))
    _fig, _ax = plt.subplots(figsize=(10, 4.5))
    _ax.plot(_steps, walk_paths[:20].T, linewidth=0.8, alpha=0.6)
    _ax.plot(_steps, _mean, color="black", linewidth=2, label="Expected position")
    _ax.plot(
        _steps,
        _mean + 2 * _spread,
        color="black",
        linestyle="--",
        label="Expected ± 2 standard deviations",
    )
    _ax.plot(_steps, _mean - 2 * _spread, color="black", linestyle="--")
    _ax.set(title="Twenty walks", xlabel="Step", ylabel="Position")
    _ax.legend()
    _fig.tight_layout()
    _fig
    return (walk_paths,)


@app.cell
def _(mo):
    mo.vstack(
        [
            mo.md(r"""
            ## 3. Where does it end up?
            """),
            mo.md(r"""
            **Notation**

            | Symbol | Meaning |
            |:---|:---|
            | $P(x_n = k)$ | Probability that the walk is at position $k$ after $n$ steps |
            | $N(\mu, \sigma^2)$ | Normal (bell-shaped) distribution with mean $\mu$ (mu) and variance $\sigma^2$ (sigma squared) |
            """).callout(kind="info"),
            mo.md(r"""
            No simulation is needed to find $P(x_n = k)$. To be at $k$ after one
            more step, the walk was at $k - 1$ and moved up, or at $k$ and stayed,
            or at $k + 1$ and moved down:

            $$P(x_{n+1} = k) = p_u P(x_n = k - 1) + p_m P(x_n = k) + p_d P(x_n = k + 1)$$

            Applying this $n$ times gives the exact distribution. The **central
            limit theorem** says it approaches a Normal distribution with the mean
            and variance of section 2.
            """),
        ]
    )


@app.cell
def _(mo, np):
    def exact_distribution(up_probability, down_probability, steps):
        """Find the probability of each final position of a trinomial walk.

        Parameters
        ----------
        up_probability, down_probability : float
            Chance of moving up or down by 1 at each step.
        steps : int
            Number of steps.

        Returns
        -------
        tuple of numpy.ndarray
            Positions from -steps to steps, and their probabilities.
        """
        middle_probability = 1 - up_probability - down_probability
        # Ordered by move: down, stay, up
        one_step = [down_probability, middle_probability, up_probability]
        probabilities = np.array([1.0])
        for _ in range(steps):
            probabilities = np.convolve(probabilities, one_step)
        return np.arange(-steps, steps + 1), probabilities

    mo.show_code()
    return (exact_distribution,)


@app.cell
def _(exact_distribution, norm, np, p_down, p_up, plt, step_count, walk_paths):
    _positions, _probabilities = exact_distribution(p_up, p_down, step_count)
    _mean = step_count * (p_up - p_down)
    _spread = np.sqrt(step_count * (p_up + p_down - (p_up - p_down) ** 2))
    _low, _high = _mean - 4 * _spread, _mean + 4 * _spread
    _shown = (_positions >= _low) & (_positions <= _high)
    _simulated = np.bincount(
        walk_paths[:, -1] + step_count, minlength=_positions.size
    ) / len(walk_paths)
    _grid = np.linspace(_low, _high, 400)
    _fig, _ax = plt.subplots(figsize=(10, 4.5))
    _ax.bar(_positions[_shown], _probabilities[_shown], label="Exact", alpha=0.5)
    _ax.plot(
        _positions[_shown],
        _simulated[_shown],
        "k.",
        label="2,000 simulated walks",
    )
    _ax.plot(
        _grid,
        norm.pdf(_grid, _mean, _spread),
        color="red",
        label="Normal approximation",
    )
    _ax.set(
        title=f"Final position after {step_count} steps",
        xlabel="Position",
        ylabel="Probability",
    )
    _ax.legend()
    _fig.tight_layout()
    _fig


@app.cell
def _(mo):
    mo.vstack(
        [
            mo.md(r"""
            ## 4. Shrinking the steps
            """),
            mo.md(r"""
            **Notation**

            | Symbol | Meaning |
            |:---|:---|
            | $T$ | Length of time covered, in years (here 1) |
            | $\Delta t$ | Length of one step, $T / n$ ($\Delta$, capital delta) |
            | $\Delta x$ | Size of one move |
            | $\nu$ | Nu: drift, the average change in position per year |
            | $\sigma$ | Sigma: volatility, the standard deviation of the change over a year |
            | $\lambda$ | Lambda: a stretch factor that sets the size of a move |
            """).callout(kind="info"),
            mo.md(r"""
            Now let each move have size $\Delta x$ and take $\Delta t$ years. We
            want one step to have mean $\nu \Delta t$ and variance
            $\sigma^2 \Delta t$. That is two conditions for the three
            probabilities (which also add to 1) once $\Delta x$ is chosen. Take
            $\Delta x = \sigma \sqrt{\lambda \Delta t}$, and then

            $$p_u = \frac{1}{2} \left( \frac{\sigma^2 \Delta t + \nu^2 \Delta t^2}
            {\Delta x^2} + \frac{\nu \Delta t}{\Delta x} \right), \qquad
            p_d = \frac{1}{2} \left( \frac{\sigma^2 \Delta t + \nu^2 \Delta t^2}
            {\Delta x^2} - \frac{\nu \Delta t}{\Delta x} \right)$$

            with $p_m = 1 - p_u - p_d$. A larger $\lambda$ means bigger but rarer
            moves. A common choice is $\lambda = 3$, which also matches the fourth
            moment of the Normal distribution when $\nu = 0$. As $\Delta t$ shrinks,
            the walk approaches **Brownian motion with drift**, whose position at
            time $T$ is $N(\nu T, \sigma^2 T)$.
            """),
        ]
    )


@app.cell
def _(mo, np):
    def matched_probabilities(drift, volatility, time_step, stretch):
        """Choose a trinomial step with a given drift and volatility.

        Parameters
        ----------
        drift : float
            Average change in position per year.
        volatility : float
            Standard deviation of the change over a year.
        time_step : float
            Length of one step in years.
        stretch : float
            The move size is volatility * sqrt(stretch * time_step).

        Returns
        -------
        tuple of float
            Move size, up probability and down probability.
        """
        move = volatility * np.sqrt(stretch * time_step)
        second_moment = volatility**2 * time_step + (drift * time_step) ** 2
        total = second_moment / move**2
        tilt = drift * time_step / move
        return move, (total + tilt) / 2, (total - tilt) / 2

    mo.show_code()
    return (matched_probabilities,)


@app.cell
def _(mo):
    # These ranges keep all three probabilities between 0 and 1
    drift_slider = mo.ui.slider(-0.2, 0.2, step=0.01, value=0.05, label=r"Drift $\nu$")
    volatility_slider = mo.ui.slider(
        0.15, 0.5, step=0.01, value=0.2, label=r"Volatility $\sigma$"
    )
    stretch_slider = mo.ui.slider(
        1.2, 4.0, step=0.1, value=3.0, label=r"Stretch $\lambda$"
    )
    fine_steps_slider = mo.ui.slider(10, 200, step=1, value=50, label="Steps $n$")
    mo.vstack([drift_slider, volatility_slider, stretch_slider, fine_steps_slider])
    return drift_slider, fine_steps_slider, stretch_slider, volatility_slider


@app.cell
def _(
    drift_slider,
    exact_distribution,
    fine_steps_slider,
    matched_probabilities,
    mo,
    norm,
    np,
    plt,
    stretch_slider,
    volatility_slider,
):
    _drift = drift_slider.value
    _volatility = volatility_slider.value
    _steps = fine_steps_slider.value
    _move, _up, _down = matched_probabilities(
        _drift, _volatility, 1.0 / _steps, stretch_slider.value
    )
    _positions, _probabilities = exact_distribution(_up, _down, _steps)
    _grid = np.linspace(_drift - 4 * _volatility, _drift + 4 * _volatility, 400)
    _fig, _ax = plt.subplots(figsize=(10, 4.5))
    # Probability divided by the gap between positions is comparable with a density
    _ax.vlines(_positions * _move, 0, _probabilities / _move, label="Trinomial walk")
    _ax.plot(
        _grid,
        norm.pdf(_grid, _drift, _volatility),
        color="red",
        label="Brownian motion with drift",
    )
    _ax.set(
        xlim=(_grid[0], _grid[-1]),
        title="Position after one year",
        xlabel="Position",
        ylabel="Probability density",
    )
    _ax.legend()
    _fig.tight_layout()
    mo.vstack(
        [
            mo.md(
                f"$\\Delta x$ = {_move:.4f}, $p_u$ = {_up:.3f}, "
                f"$p_m$ = {1 - _up - _down:.3f}, $p_d$ = {_down:.3f}"
            ),
            _fig,
            mo.md(r"""
            When $p_m$ is close to 0 (small $\lambda$) the walk is nearly binomial:
            it has to move at almost every step, so neighbouring positions take
            turns to be likely and unlikely.
            """),
        ]
    )


@app.cell
def _(mo):
    mo.vstack(
        [
            mo.md(r"""
            ## 5. Pricing an option with the walk
            """),
            mo.md(r"""
            **Notation**

            | Symbol | Meaning |
            |:---|:---|
            | $S_0$, $S_T$ | Share price today and after $T$ years |
            | $K$ | Strike: the price at which a call option lets you buy the share |
            | $r$ | Risk-free rate, continuously compounded, per year |
            | $e^x$ | $e$ (about 2.718) raised to the power $x$ |
            | $\max(a, b)$ | The larger of $a$ and $b$ |
            """).callout(kind="info"),
            mo.md(r"""
            Let the walk describe the logarithm of a share price,
            $S_T = S_0 e^{x_n \Delta x}$. For pricing, use the **risk-neutral**
            drift $\nu = r - \frac{1}{2}\sigma^2$, under which the share grows like
            cash in the limit. The price of a call is then the discounted average
            payoff

            $$V_0 = e^{-rT}\, \mathbb{E}\left[ \max(S_T - K, 0) \right]$$

            Here $S_0 = K = 100$ and $r = 0.05$; $\sigma$ and $\lambda$ come from
            the sliders above. The drift slider is not used. As $n$ grows the
            answer approaches the Black–Scholes price.
            """),
        ]
    )


@app.cell
def _(exact_distribution, matched_probabilities, mo, np):
    def price_call(spot, strike, rate, volatility, stretch, steps, years=1.0):
        """Price a European call with a trinomial walk in the log price.

        Parameters
        ----------
        spot, strike : float
            Share price today and strike.
        rate, volatility : float
            Continuously compounded risk-free rate and volatility, per year.
        stretch : float
            Sets the move size; see matched_probabilities.
        steps : int
            Number of steps.
        years : float
            Time to expiry in years.

        Returns
        -------
        float
            The call price.
        """
        drift = rate - volatility**2 / 2
        move, up, down = matched_probabilities(
            drift, volatility, years / steps, stretch
        )
        positions, probabilities = exact_distribution(up, down, steps)
        payoffs = np.maximum(spot * np.exp(positions * move) - strike, 0)
        return np.exp(-rate * years) * np.sum(probabilities * payoffs)

    mo.show_code()
    return (price_call,)


@app.cell
def _(mo, norm, np, plt, price_call, stretch_slider, volatility_slider):
    _sigma = volatility_slider.value
    # An at-the-money call with one year to expiry
    _spot, _strike, _rate = 100.0, 100.0, 0.05
    _d1 = (np.log(_spot / _strike) + _rate + _sigma**2 / 2) / _sigma
    black_scholes_price = _spot * norm.cdf(_d1) - _strike * np.exp(-_rate) * norm.cdf(
        _d1 - _sigma
    )
    _step_counts = np.arange(10, 201)
    _prices = [
        price_call(_spot, _strike, _rate, _sigma, stretch_slider.value, _n)
        for _n in _step_counts
    ]
    _fig, _ax = plt.subplots(figsize=(10, 4.5))
    _ax.plot(_step_counts, _prices, label="Trinomial walk")
    _ax.axhline(
        black_scholes_price,
        color="red",
        linestyle="--",
        label=f"Black-Scholes {black_scholes_price:.3f}",
    )
    _ax.set(
        title="The price settles down as the steps shrink",
        xlabel="Number of steps",
        ylabel="Call price",
    )
    _ax.legend()
    _fig.tight_layout()
    _fig
    return (black_scholes_price,)


@app.cell
def _(mo):
    mo.md(r"""
    ## Predict, then reveal

    Go back to the first walk. **Raise $p_u$ and $p_d$ by 0.05 each**, so that
    staying put becomes less likely. What happens to the expected position, and to
    the spread? Decide, then open the answer.
    """)


@app.cell
def _(mo, np, p_down, p_up, step_count):
    _mean = step_count * (p_up - p_down)
    _variance = step_count * (p_up + p_down - (p_up - p_down) ** 2)
    mo.accordion(
        {
            "Show the answer": mo.md(
                rf"""
                The **expected position does not change**: it depends on
                $p_u - p_d$, so it stays at {_mean:.1f}.

                The **spread grows**. The standard deviation (the square root of the
                variance) goes from {np.sqrt(_variance):.2f} to
                {np.sqrt(_variance + 0.1 * step_count):.2f} after {step_count}
                steps. Fewer pauses mean more movement in both directions.
                """
            )
        }
    )


@app.cell
def _(mo):
    mo.md(r"""
    ## Summary

    - A trinomial walk moves up, stays or moves down, with probabilities that add
      to 1.
    - Its mean and variance both grow in proportion to the number of steps, and its
      distribution approaches the Normal.
    - With moves of size $\sigma \sqrt{\lambda \Delta t}$ and matched probabilities,
      it approaches Brownian motion with drift.
    - The spare choice, $\lambda$, is what a two-way (binomial) walk does not have.
      Trinomial trees use it, and are closely related to explicit finite-difference
      methods for the Black–Scholes equation.
    """).callout(kind="info")


if __name__ == "__main__":
    app.run()
