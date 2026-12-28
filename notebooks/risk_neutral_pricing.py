import marimo

__generated_with = "0.26.1"
app = marimo.App(width="full")


@app.cell
def _():
    import marimo as mo
    import matplotlib.pyplot as plt
    import numpy as np
    from scipy.stats import lognorm, norm

    return lognorm, mo, norm, np, plt


@app.cell
def _():
    SPOT = 100.0
    HORIZON = 1.0  # years
    return HORIZON, SPOT


@app.cell
def _(mo):
    mo.md(r"""
    # Risk-neutral pricing

    A share is risky, so investors expect it to earn more than cash in the bank. It
    seems natural that an option on the share should be priced using that expected
    growth. It is not.

    An option can be **copied** by holding some shares and some cash. Its price is
    the cost of the copy, and that cost does not depend on where you think the share
    is heading. The arithmetic turns out to be the same as pretending that every
    asset grows at the risk-free rate. That pretend world is the **risk-neutral**
    one.

    This notebook shows it twice: with a share that can only go up or down, and then
    with a share that follows a continuous random path.
    """)


@app.cell
def _(mo):
    mo.vstack(
        [
            mo.md(r"""
            ## 1. A share with two possible futures
            """),
            mo.md(r"""
            **Notation**

            | Symbol | Meaning |
            |:---|:---|
            | $S_0$ | Price of the share today |
            | $u$, $d$ | Up and down factors: in a year the share is worth $S_0 u$ or $S_0 d$ |
            | $K$ | Strike: the price at which the call option lets you buy the share |
            | $r$ | Risk-free rate, continuously compounded, per year |
            | $T$ | Time to expiry in years (here 1) |
            | $e^{rT}$ | What 1 in the bank grows to; $e$ is about 2.718 |
            | $V^+$, $V^-$ | Value of the option at expiry after an up and a down move |
            | $\max(a, b)$ | The larger of $a$ and $b$ |
            """).callout(kind="info"),
            mo.md(r"""
            A European **call option** pays $\max(S - K, 0)$ at expiry, where $S$ is
            the share price then. So $V^+ = \max(S_0 u - K, 0)$ and
            $V^- = \max(S_0 d - K, 0)$. The share starts at $S_0 = 100$. Choose the
            rest.
            """),
        ]
    )


@app.cell
def _(mo):
    # The slider ranges keep d < exp(rT) < u, without which there is free money
    up_slider = mo.ui.slider(1.15, 1.5, step=0.05, value=1.2, label=r"Up factor $u$")
    down_slider = mo.ui.slider(
        0.5, 0.95, step=0.05, value=0.8, label=r"Down factor $d$"
    )
    strike_slider = mo.ui.slider(90, 110, step=1, value=100, label=r"Strike $K$")
    rate_slider = mo.ui.slider(
        0.0, 0.1, step=0.01, value=0.05, label=r"Risk-free rate $r$"
    )
    mo.vstack([up_slider, down_slider, strike_slider, rate_slider])
    return down_slider, rate_slider, strike_slider, up_slider


@app.cell
def _(down_slider, rate_slider, strike_slider, up_slider):
    up = up_slider.value
    down = down_slider.value
    strike = strike_slider.value
    rate = rate_slider.value
    return down, rate, strike, up


@app.cell
def _(mo):
    mo.vstack(
        [
            mo.md(r"""
            ## 2. Price the option by hedging it
            """),
            mo.md(r"""
            **Notation**

            | Symbol | Meaning |
            |:---|:---|
            | $\Delta$ | Delta: the number of shares held against the option |
            | $\Pi$ | Pi: value of the portfolio "one option, less $\Delta$ shares" |
            | $V_0$ | Price of the option today |
            """).callout(kind="info"),
            mo.md(r"""
            Buy the option and sell $\Delta$ shares: $\Pi = V - \Delta S$. Choose
            $\Delta$ so that $\Pi$ is worth the same after an up move as after a down
            move:

            $$V^+ - \Delta S_0 u = V^- - \Delta S_0 d
            \quad\Longrightarrow\quad
            \Delta = \frac{V^+ - V^-}{S_0 (u - d)}$$

            The portfolio now has **no risk**, so it must earn the risk-free rate, or
            someone could make money for nothing. Its value today is its value at
            expiry discounted at $r$:

            $$V_0 - \Delta S_0 = e^{-rT} \left( V^+ - \Delta S_0 u \right)$$

            Nowhere did we need the chance of an up move.
            """),
        ]
    )


@app.cell
def _(mo, np):
    def price_by_hedging(spot, strike_price, up_factor, down_factor, risk_free, years):
        """Price a call on a one-step tree by removing its risk.

        Parameters
        ----------
        spot, strike_price : float
            Share price today and strike.
        up_factor, down_factor : float
            Multipliers of the share price over the step.
        risk_free : float
            Continuously compounded rate per year.
        years : float
            Length of the step in years.

        Returns
        -------
        tuple of float
            The option price and delta.
        """
        value_up = max(spot * up_factor - strike_price, 0)
        value_down = max(spot * down_factor - strike_price, 0)
        delta = (value_up - value_down) / (spot * (up_factor - down_factor))
        riskless_at_expiry = value_up - delta * spot * up_factor
        price = delta * spot + np.exp(-risk_free * years) * riskless_at_expiry
        return price, delta

    mo.show_code()
    return (price_by_hedging,)


@app.cell
def _(HORIZON, SPOT, down, mo, price_by_hedging, rate, strike, up):
    tree_price, tree_delta = price_by_hedging(SPOT, strike, up, down, rate, HORIZON)
    mo.md(f"**Delta** = {tree_delta:.4f} shares. **Option price** = {tree_price:.4f}.")
    return tree_delta, tree_price


@app.cell
def _(mo):
    mo.vstack(
        [
            mo.md(r"""
            ## 3. The same price, written as an expectation
            """),
            mo.md(r"""
            **Notation**

            | Symbol | Meaning |
            |:---|:---|
            | $p$ | Risk-neutral probability of an up move |
            | $\mathbb{Q}$ | The risk-neutral measure: the world in which the chance of an up move is $p$ |
            | $\mathbb{E}^{\mathbb{Q}}[\cdot]$ | Expectation (probability-weighted average) in that world |
            | $S_T$ | Share price at expiry |
            """).callout(kind="info"),
            mo.md(r"""
            Substitute $\Delta$ into the last equation and rearrange:

            $$V_0 = e^{-rT} \left[ p V^+ + (1 - p) V^- \right],
            \qquad p = \frac{e^{rT} - d}{u - d}$$

            Since $d < e^{rT} < u$, $p$ lies between 0 and 1, so it behaves like a
            probability. Using it, the share is expected to grow exactly as fast as
            cash, $\mathbb{E}^{\mathbb{Q}}[S_T] = S_0 e^{rT}$, and every price is a
            discounted expected payoff. $p$ is **not** a forecast: it comes only from
            $u$, $d$ and $r$.
            """),
        ]
    )


@app.cell
def _(HORIZON, SPOT, down, mo, np, rate, strike, up):
    risk_neutral_probability = (np.exp(rate * HORIZON) - down) / (up - down)
    expected_price = np.exp(-rate * HORIZON) * (
        risk_neutral_probability * max(SPOT * up - strike, 0)
        + (1 - risk_neutral_probability) * max(SPOT * down - strike, 0)
    )

    mo.show_code()
    return expected_price, risk_neutral_probability


@app.cell
def _(expected_price, mo, risk_neutral_probability, tree_price):
    mo.md(
        f"$p$ = {risk_neutral_probability:.4f}. Discounted expected payoff = "
        f"**{expected_price:.4f}**, matching the hedging price of {tree_price:.4f}."
    )


@app.cell
def _(mo):
    mo.vstack(
        [
            mo.md(r"""
            ## 4. What about the real probability?
            """),
            mo.md(r"""
            **Notation**

            | Symbol | Meaning |
            |:---|:---|
            | $\mathbb{P}$ | The real-world measure: what actually tends to happen |
            | $p^{\mathbb{P}}$ | Real-world probability of an up move |
            """).callout(kind="info"),
            mo.md(r"""
            Suppose you believe the share goes up with probability $p^{\mathbb{P}}$.
            Averaging the payoff with your belief and discounting at $r$ gives a
            different number. Move the slider to see it.
            """),
        ]
    )


@app.cell
def _(mo):
    belief_slider = mo.ui.slider(
        0.05,
        0.95,
        step=0.05,
        value=0.7,
        label=r"Real-world probability $p^{\mathbb{P}}$",
    )
    belief_slider
    return (belief_slider,)


@app.cell
def _(
    HORIZON,
    SPOT,
    belief_slider,
    down,
    np,
    plt,
    rate,
    risk_neutral_probability,
    strike,
    tree_price,
    up,
):
    _probabilities = np.linspace(0, 1, 101)
    _naive = np.exp(-rate * HORIZON) * (
        _probabilities * max(SPOT * up - strike, 0)
        + (1 - _probabilities) * max(SPOT * down - strike, 0)
    )
    _fig, _ax = plt.subplots(figsize=(10, 4.5))
    _ax.plot(_probabilities, _naive, label="Average under your belief, discounted at r")
    _ax.axhline(tree_price, color="black", label="Price from hedging")
    _ax.axvline(
        risk_neutral_probability,
        color="grey",
        linestyle=":",
        label=f"Risk-neutral p = {risk_neutral_probability:.3f}",
    )
    _ax.axvline(
        belief_slider.value,
        color="red",
        linestyle="--",
        label=f"Your belief = {belief_slider.value:.2f}",
    )
    _ax.set(
        title="Only one of these depends on what you believe",
        xlabel="Real-world probability of an up move",
        ylabel="Option value today",
    )
    _ax.legend()
    _fig.tight_layout()
    _fig


@app.cell
def _(mo):
    mo.md(r"""
    ### Why the other number is wrong

    Suppose a trader quotes the option at your average. Sell it to them if their
    price is high (buy it if it is low), and take the other side with the copy:
    $\Delta$ shares plus cash, which costs $V_0$. The copy pays exactly what the
    option pays, so the difference in price is profit, whichever way the share moves.
    """)


@app.cell
def _(
    HORIZON,
    SPOT,
    belief_slider,
    down,
    mo,
    np,
    rate,
    strike,
    tree_delta,
    tree_price,
    up,
):
    _quote = np.exp(-rate * HORIZON) * (
        belief_slider.value * max(SPOT * up - strike, 0)
        + (1 - belief_slider.value) * max(SPOT * down - strike, 0)
    )
    # +1 when we sell an expensive option, -1 when we buy a cheap one
    _side = 1 if _quote >= tree_price else -1
    _cash = _quote - tree_delta * SPOT
    _rows = []
    for _move, _factor in (("Up", up), ("Down", down)):
        _share = SPOT * _factor
        _option = -_side * max(_share - strike, 0)
        _shares = _side * tree_delta * _share
        _bank = _side * _cash * np.exp(rate * HORIZON)
        _rows.append(
            {
                "Move": _move,
                "Share price": f"{_share:.2f}",
                "Option": f"{_option:.2f}",
                "Shares": f"{_shares:.2f}",
                "Cash": f"{_bank:.2f}",
                "Profit": f"{_option + _shares + _bank:.2f}",
            }
        )
    mo.vstack(
        [
            mo.md(
                f"Quoted price {_quote:.4f}, cost of the copy {tree_price:.4f}. "
                f"We {'sell' if _side == 1 else 'buy'} the option. Values at expiry:"
            ),
            mo.ui.table(_rows, selection=None),
        ]
    )


@app.cell
def _(mo):
    mo.vstack(
        [
            mo.md(r"""
            ## 5. A continuous share price
            """),
            mo.md(r"""
            **Notation**

            | Symbol | Meaning |
            |:---|:---|
            | $dS$, $dt$ | Tiny changes in the share price and in time |
            | $\mu$ | Mu: drift, the expected growth rate of the share per year |
            | $\sigma$ | Sigma: volatility, the size of the random moves per year |
            | $W_t$ | Brownian motion (a continuous random walk) under $\mathbb{P}$ |
            | $W^{\mathbb{Q}}_t$ | Brownian motion under $\mathbb{Q}$ |
            | $\theta$ | Theta: the market price of risk, extra return per unit of volatility |
            | $\ln$ | Natural logarithm |
            | $\sqrt{T}$ | Square root of $T$ |
            | $Z$ | A standard Normal random number (mean 0, standard deviation 1) |
            """).callout(kind="info"),
            mo.md(r"""
            The usual model (geometric Brownian motion) is

            $$dS = \mu S\, dt + \sigma S\, dW_t$$

            Define $\theta = (\mu - r)/\sigma$ and $W^{\mathbb{Q}}_t = W_t + \theta t$.
            The same equation becomes

            $$dS = r S\, dt + \sigma S\, dW^{\mathbb{Q}}_t$$

            **Girsanov's theorem** says there is a measure $\mathbb{Q}$ under which
            $W^{\mathbb{Q}}_t$ is a Brownian motion. So changing measure replaces the
            drift $\mu$ with $r$ and leaves the volatility alone. At expiry,

            $$\ln S_T = \ln S_0 + \left( \text{growth} - \tfrac{1}{2}\sigma^2 \right) T +
            \sigma \sqrt{T}\, Z$$

            where the growth rate is $\mu$ in the real world and $r$ in the
            risk-neutral one.
            """),
        ]
    )


@app.cell
def _(mo):
    drift_slider = mo.ui.slider(
        -0.05, 0.25, step=0.01, value=0.12, label=r"Drift $\mu$"
    )
    volatility_slider = mo.ui.slider(
        0.15, 0.5, step=0.01, value=0.2, label=r"Volatility $\sigma$"
    )
    mo.vstack([drift_slider, volatility_slider])
    return drift_slider, volatility_slider


@app.cell
def _(drift_slider, volatility_slider):
    drift = drift_slider.value
    volatility = volatility_slider.value
    return drift, volatility


@app.cell
def _(mo):
    mo.md(r"""
    The strike $K$ and the rate $r$ are still those chosen in section 1. The chart
    shows where the share might end up in each world.
    """)


@app.cell
def _(HORIZON, SPOT, drift, lognorm, np, plt, rate, strike, volatility):
    _prices = np.linspace(20, 250, 500)
    _fig, _ax = plt.subplots(figsize=(10, 4.5))
    for _growth, _colour, _label in (
        (drift, "tab:red", "Real world (growth μ)"),
        (rate, "tab:blue", "Risk-neutral (growth r)"),
    ):
        _density = lognorm.pdf(
            _prices,
            s=volatility * np.sqrt(HORIZON),
            scale=SPOT * np.exp((_growth - volatility**2 / 2) * HORIZON),
        )
        _ax.plot(_prices, _density, color=_colour, label=_label)
    _ax.axvline(strike, color="grey", linestyle=":", label=f"Strike {strike}")
    _ax.set(
        title="Share price at expiry under the two measures",
        xlabel="Share price at expiry",
        ylabel="Probability density",
    )
    _ax.legend()
    _fig.tight_layout()
    _fig


@app.cell
def _(mo):
    mo.vstack(
        [
            mo.md(r"""
            ## 6. Three simulations and a formula
            """),
            mo.md(r"""
            **Notation**

            | Symbol | Meaning |
            |:---|:---|
            | $\Lambda_T$ | Capital lambda: the Radon–Nikodym derivative $d\mathbb{Q}/d\mathbb{P}$, a weight that turns real-world averages into risk-neutral ones |
            | $\mathbb{E}^{\mathbb{P}}[\cdot]$ | Expectation in the real world |
            | $N(x)$ | Probability that a standard Normal number is at most $x$ |
            | $d_1$, $d_2$ | The two Black–Scholes terms, defined below |
            """).callout(kind="info"),
            mo.md(r"""
            The price is $V_0 = e^{-rT}\, \mathbb{E}^{\mathbb{Q}}[\max(S_T - K, 0)]$.
            You can still simulate in the real world, provided each outcome is
            re-weighted:

            $$V_0 = e^{-rT}\, \mathbb{E}^{\mathbb{P}}[\Lambda_T \max(S_T - K, 0)],
            \qquad
            \Lambda_T = \exp\left( -\theta \sqrt{T}\, Z - \tfrac{1}{2} \theta^2 T \right)$$

            Here $\exp(x)$ means $e^x$. For a call the expectation also has an exact
            answer, the **Black–Scholes formula**:

            $$V_0 = S_0 N(d_1) - K e^{-rT} N(d_2), \qquad
            d_{1,2} = \frac{\ln(S_0 / K) + (r \pm \tfrac{1}{2}\sigma^2) T}
            {\sigma \sqrt{T}}$$
            """),
        ]
    )


@app.cell
def _(mo, norm, np):
    def black_scholes_call(spot, strike_price, risk_free, sigma, years):
        """Price a European call with the Black-Scholes formula.

        Parameters
        ----------
        spot, strike_price : float
            Share price today and strike.
        risk_free : float
            Continuously compounded rate per year.
        sigma : float
            Volatility per year.
        years : float
            Time to expiry in years.

        Returns
        -------
        float
            The call price.
        """
        spread = sigma * np.sqrt(years)
        d1 = (np.log(spot / strike_price) + (risk_free + sigma**2 / 2) * years) / spread
        d2 = d1 - spread
        discounted_strike = strike_price * np.exp(-risk_free * years)
        return spot * norm.cdf(d1) - discounted_strike * norm.cdf(d2)

    mo.show_code()
    return (black_scholes_call,)


@app.cell
def _(HORIZON, SPOT, drift, mo, np, rate, strike, volatility):
    _normals = np.random.default_rng(42).standard_normal(100_000)
    _shock = volatility * np.sqrt(HORIZON) * _normals
    _discount = np.exp(-rate * HORIZON)

    _prices_q = SPOT * np.exp((rate - volatility**2 / 2) * HORIZON + _shock)
    _prices_p = SPOT * np.exp((drift - volatility**2 / 2) * HORIZON + _shock)

    _theta = (drift - rate) / volatility
    _weights = np.exp(-_theta * np.sqrt(HORIZON) * _normals - _theta**2 * HORIZON / 2)

    simulated_values = {
        "Risk-neutral paths": _discount * np.maximum(_prices_q - strike, 0),
        "Real-world paths, unweighted (wrong)": _discount
        * np.maximum(_prices_p - strike, 0),
        "Real-world paths, weighted": _discount
        * _weights
        * np.maximum(_prices_p - strike, 0),
    }

    mo.show_code()
    return (simulated_values,)


@app.cell
def _(
    HORIZON,
    SPOT,
    black_scholes_call,
    mo,
    np,
    rate,
    simulated_values,
    strike,
    volatility,
):
    exact_price = black_scholes_call(SPOT, strike, rate, volatility, HORIZON)
    _rows = [
        {
            "Method": _method,
            "Value": f"{_values.mean():.3f}",
            "Standard error": f"{_values.std(ddof=1) / np.sqrt(_values.size):.3f}",
        }
        for _method, _values in simulated_values.items()
    ]
    _rows.append(
        {
            "Method": "Black-Scholes formula",
            "Value": f"{exact_price:.3f}",
            "Standard error": "exact",
        }
    )
    mo.vstack(
        [
            mo.ui.table(_rows, selection=None),
            mo.md(r"""
            Each simulation uses 100,000 outcomes. The **standard error** is the
            typical size of the sampling error. The risk-neutral and weighted
            estimates agree with the formula to within a few standard errors. The
            unweighted real-world estimate moves with the drift, and is only right
            when $\mu = r$.
            """).callout(kind="info"),
        ]
    )
    return (exact_price,)


@app.cell
def _(mo):
    mo.md(r"""
    ## Predict, then reveal

    Your research says the share will do much better than you thought: **$\mu$ rises
    by 0.10**. What happens to the price of the call? Decide, then open the answer.
    """)


@app.cell
def _(
    HORIZON,
    SPOT,
    black_scholes_call,
    drift,
    exact_price,
    mo,
    np,
    rate,
    strike,
    volatility,
):
    def _unweighted(growth):
        # Black-Scholes with rate = growth is discounted at growth, so re-base to r
        return np.exp((growth - rate) * HORIZON) * black_scholes_call(
            SPOT, strike, growth, volatility, HORIZON
        )

    mo.accordion(
        {
            "Show the answer": mo.md(
                rf"""
                **Nothing.** The price stays at {exact_price:.3f}, because $\mu$ is not
                in the Black–Scholes formula. The cost of copying the option depends on
                $S_0$, $K$, $r$, $\sigma$ and $T$ only.

                The unweighted real-world average would rise, from
                {_unweighted(drift):.3f} to {_unweighted(drift + 0.1):.3f}, but it is
                not a price.

                This assumes the share price today stays at {SPOT:.0f}. If the news
                became public, the share price itself would probably move, and the
                option with it.
                """
            )
        }
    )


@app.cell
def _(mo):
    mo.md(r"""
    ## Summary

    - An option's price is the cost of copying it with shares and cash, so real-world
      probabilities and the drift $\mu$ do not enter it.
    - That cost equals the expected payoff under the risk-neutral measure
      $\mathbb{Q}$, discounted at $r$.
    - $\mathbb{Q}$ is a calculating device, not a forecast, and it does not assume
      that investors are indifferent to risk.
    - Changing measure changes the drift from $\mu$ to $r$ and keeps $\sigma$.
    - The argument relies on being able to copy the option: trading with no costs,
      borrowing and lending at $r$, and a model in which shares and cash can
      reproduce every payoff. Real markets satisfy these only roughly.
    """).callout(kind="info")


if __name__ == "__main__":
    app.run()
