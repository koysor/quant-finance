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
def _():
    SPOT = 100.0
    HORIZON = 1.0  # years
    return HORIZON, SPOT


@app.cell
def _(mo):
    mo.md(r"""
    # Real-world pricing

    Option prices are usually worked out in an artificial "risk-neutral" world
    where every asset grows at the risk-free rate. They do not have to be. You can
    stay with the **real** probabilities, as long as you discount each outcome by
    the right amount: the value of one particular portfolio, the
    **growth-optimal portfolio**.

    You will see why the risk-free rate is the wrong discount rate in the real
    world, build the portfolio that does the job, and check that it gives the
    Black–Scholes price.
    """)


@app.cell
def _(mo):
    mo.vstack(
        [
            mo.md(r"""
            ## 1. The setting
            """),
            mo.md(r"""
            **Notation**

            | Symbol | Meaning |
            |:---|:---|
            | $S_0$, $S_T$ | Share price today (100) and at time $T$ |
            | $T$ | Time to expiry in years (here 1) |
            | $K$ | Strike: the price at which a call option lets you buy the share |
            | $r$ | Risk-free rate, continuously compounded, per year |
            | $\mu$ | Mu: the expected growth rate of the share per year |
            | $\sigma$ | Sigma: volatility, the size of the random moves per year |
            | $\exp(x)$, $e^x$ | $e$ (about 2.718) raised to the power $x$ |
            | $Z$ | A standard Normal random number (mean 0, standard deviation 1) |
            | $\sqrt{T}$ | Square root of $T$ |
            | $\max(a, b)$ | The larger of $a$ and $b$ |
            """).callout(kind="info"),
            mo.md(r"""
            The share follows geometric Brownian motion, so at expiry

            $$S_T = S_0 \exp\left( (\mu - \tfrac{1}{2}\sigma^2) T +
            \sigma \sqrt{T}\, Z \right)$$

            A call option pays $\max(S_T - K, 0)$. Choose the market.
            """),
        ]
    )


@app.cell
def _(mo):
    drift_slider = mo.ui.slider(
        -0.02, 0.2, step=0.01, value=0.1, label=r"Share growth $\mu$"
    )
    volatility_slider = mo.ui.slider(
        0.15, 0.5, step=0.01, value=0.2, label=r"Volatility $\sigma$"
    )
    rate_slider = mo.ui.slider(
        0.0, 0.08, step=0.01, value=0.04, label=r"Risk-free rate $r$"
    )
    strike_slider = mo.ui.slider(80, 120, step=1, value=100, label=r"Strike $K$")
    mo.vstack([drift_slider, volatility_slider, rate_slider, strike_slider])
    return drift_slider, rate_slider, strike_slider, volatility_slider


@app.cell
def _(drift_slider, rate_slider, strike_slider, volatility_slider):
    drift = drift_slider.value
    volatility = volatility_slider.value
    rate = rate_slider.value
    strike = strike_slider.value
    return drift, rate, strike, volatility


@app.cell
def _(mo):
    mo.vstack(
        [
            mo.md(r"""
            ## 2. Which discount rate?
            """),
            mo.md(r"""
            **Notation**

            | Symbol | Meaning |
            |:---|:---|
            | $V_0$ | Price of the option today |
            | $\mathbb{P}$ | The real-world measure: actual probabilities |
            | $\mathbb{E}^{\mathbb{P}}[\cdot]$ | Average using those probabilities |
            | $N(x)$ | Probability that a standard Normal number is at most $x$ |
            | $d_1$, $d_2$ | The two Black–Scholes terms |
            | $\mu_V$ | Expected growth rate of the option itself over its life |
            | $\ln$ | Natural logarithm |
            """).callout(kind="info"),
            mo.md(r"""
            The Black–Scholes formula gives the price of a call:

            $$V_0 = S_0 N(d_1) - K e^{-rT} N(d_2), \qquad
            d_{1,2} = \frac{\ln(S_0 / K) + (r \pm \tfrac{1}{2}\sigma^2) T}
            {\sigma \sqrt{T}}$$

            In the real world you could discount the expected payoff to get that
            price, but only at the rate the option is expected to earn:

            $$V_0 = e^{-\mu_V T}\, \mathbb{E}^{\mathbb{P}}[\max(S_T - K, 0)]
            \quad\Longrightarrow\quad
            \mu_V = \frac{1}{T} \ln \frac{\mathbb{E}^{\mathbb{P}}[\max(S_T - K, 0)]}
            {V_0}$$

            A call is a geared position in the share, so when $\mu > r$ it must be
            expected to earn more than the share. The catch: you need $V_0$ to
            find $\mu_V$, so this cannot be used to price anything.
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
def _(black_scholes_call, mo, np):
    def option_growth_rate(spot, strike_price, risk_free, growth, sigma, years):
        """Find the real-world growth rate expected of a call over its life.

        Parameters
        ----------
        spot, strike_price : float
            Share price today and strike.
        risk_free, growth : float
            Risk-free rate and expected share growth rate, per year.
        sigma : float
            Volatility per year.
        years : float
            Time to expiry in years.

        Returns
        -------
        float
            The continuously compounded rate per year.
        """
        price = black_scholes_call(spot, strike_price, risk_free, sigma, years)
        # Compounding the formula at the growth rate gives the expected payoff
        expected_payoff = np.exp(growth * years) * black_scholes_call(
            spot, strike_price, growth, sigma, years
        )
        return np.log(expected_payoff / price) / years

    mo.show_code()
    return (option_growth_rate,)


@app.cell
def _(
    HORIZON,
    SPOT,
    black_scholes_call,
    drift,
    mo,
    option_growth_rate,
    rate,
    strike,
    volatility,
):
    exact_price = black_scholes_call(SPOT, strike, rate, volatility, HORIZON)
    growth_of_option = option_growth_rate(
        SPOT, strike, rate, drift, volatility, HORIZON
    )
    mo.md(
        f"Price **{exact_price:.3f}**. Expected growth per year: cash "
        f"{rate:.1%}, share {drift:.1%}, option **{growth_of_option:.1%}**."
    )
    return (exact_price,)


@app.cell
def _(mo):
    mo.vstack(
        [
            mo.md(r"""
            ## 3. The growth-optimal portfolio
            """),
            mo.md(r"""
            **Notation**

            | Symbol | Meaning |
            |:---|:---|
            | $w$ | Fraction of wealth held in the share; the rest, $1 - w$, is in cash |
            | $g(w)$ | Long-run growth rate of wealth: the average of its logarithm, per year |
            | $w^*$ | The fraction that makes $g$ largest |
            | $\theta$ | Theta: the market price of risk, $(\mu - r) / \sigma$ |
            | $\Pi^*_t$ | Value at time $t$ of the portfolio holding $w^*$, starting from 1 |
            """).callout(kind="info"),
            mo.md(r"""
            Keep a fraction $w$ of your wealth in the share, rebalancing all the
            time. By Itô's lemma the logarithm of your wealth grows on average at

            $$g(w) = r + w (\mu - r) - \tfrac{1}{2} w^2 \sigma^2$$

            The last term is the price of volatility. Setting the derivative to
            zero gives the best fraction, also known as the **Kelly** fraction:

            $$w^* = \frac{\mu - r}{\sigma^2}$$

            The value of that portfolio at expiry is

            $$\Pi^*_T = \exp\left( (r + \tfrac{1}{2}\theta^2) T +
            \theta \sqrt{T}\, Z \right)$$

            with the same $Z$ that moves the share.
            """),
        ]
    )


@app.cell
def _(drift, np, plt, rate, volatility):
    best_fraction = (drift - rate) / volatility**2
    _fractions = np.linspace(best_fraction - 4, best_fraction + 4, 200)
    _growth = rate + _fractions * (drift - rate) - _fractions**2 * volatility**2 / 2
    _fig, _ax = plt.subplots(figsize=(10, 4.5))
    _ax.plot(_fractions, _growth)
    _ax.axvline(
        best_fraction,
        color="red",
        linestyle="--",
        label=f"Best fraction w* = {best_fraction:.2f}",
    )
    _ax.axhline(rate, color="grey", linestyle=":", label="Cash only")
    _ax.set(
        title="Too much of a good thing lowers growth",
        xlabel="Fraction of wealth in the share",
        ylabel="Long-run growth rate per year",
    )
    _ax.legend()
    _fig.tight_layout()
    _fig


@app.cell
def _(mo):
    mo.vstack(
        [
            mo.md(r"""
            ## 4. Pricing with real probabilities
            """),
            mo.md(r"""
            Measure every payoff in units of the growth-optimal portfolio, then
            average with the **real** probabilities. Since $\Pi^*_0 = 1$,

            $$V_0 = \mathbb{E}^{\mathbb{P}}\left[
            \frac{\max(S_T - K, 0)}{\Pi^*_T} \right]$$

            This is the **real-world pricing formula**. Measured this way, prices
            are martingales under $\mathbb{P}$: their best forecast is today's
            value. No second set of probabilities appears.
            """),
        ]
    )


@app.cell
def _(HORIZON, SPOT, drift, mo, np, rate, strike, volatility):
    _normals = np.random.default_rng(42).standard_normal(100_000)
    _root_time = np.sqrt(HORIZON)
    _theta = (drift - rate) / volatility

    share_at_expiry = SPOT * np.exp(
        (drift - volatility**2 / 2) * HORIZON + volatility * _root_time * _normals
    )
    best_portfolio = np.exp(
        (rate + _theta**2 / 2) * HORIZON + _theta * _root_time * _normals
    )

    priced_values = {
        "Cash (1 today)": np.exp(rate * HORIZON) / best_portfolio,
        "Share": share_at_expiry / best_portfolio,
        "Call option": np.maximum(share_at_expiry - strike, 0) / best_portfolio,
    }

    mo.show_code()
    return (priced_values,)


@app.cell
def _(SPOT, exact_price, mo, np, priced_values):
    _known = {"Cash (1 today)": 1.0, "Share": SPOT, "Call option": exact_price}
    _rows = [
        {
            "Asset": _asset,
            "Real-world average of payoff / portfolio": f"{_values.mean():.3f}",
            "Standard error": f"{_values.std(ddof=1) / np.sqrt(_values.size):.3f}",
            "Price today": f"{_known[_asset]:.3f}",
        }
        for _asset, _values in priced_values.items()
    ]
    mo.vstack(
        [
            mo.ui.table(_rows, selection=None),
            mo.md(r"""
            One formula recovers the price of cash, of the share and of the option.
            The differences are sampling error from 100,000 outcomes, a few
            **standard errors** at most.
            """).callout(kind="info"),
        ]
    )


@app.cell
def _(mo):
    mo.vstack(
        [
            mo.md(r"""
            ## 5. What a pound is worth in each outcome
            """),
            mo.md(r"""
            **Notation**

            | Symbol | Meaning |
            |:---|:---|
            | $1 / \Pi^*_T$ | The **deflator**: today's value of 1 paid in a given outcome, per unit of probability |
            | $\Lambda_T$ | Capital lambda: the weight that turns real-world averages into risk-neutral ones |
            """).callout(kind="info"),
            mo.md(r"""
            The deflator is the risk-neutral method in disguise:

            $$\frac{1}{\Pi^*_T} = e^{-rT} \Lambda_T, \qquad
            \Lambda_T = \exp\left( -\theta \sqrt{T}\, Z - \tfrac{1}{2} \theta^2 T \right)$$

            When $\mu > r$, money is worth more in outcomes where the share has
            fallen, because that is when investors are poorer.
            """),
        ]
    )


@app.cell
def _(HORIZON, best_portfolio, np, plt, rate, share_at_expiry):
    _order = np.argsort(share_at_expiry)
    _fig, _ax = plt.subplots(figsize=(10, 4.5))
    _ax.plot(share_at_expiry[_order], 1 / best_portfolio[_order], label="Deflator")
    _ax.axhline(
        np.exp(-rate * HORIZON),
        color="grey",
        linestyle=":",
        label="Discounting at r only",
    )
    _ax.set(
        xlim=(40, 200),
        title="Value today of 1 paid in each outcome",
        xlabel="Share price at expiry",
        ylabel="Deflator",
    )
    _ax.legend()
    _fig.tight_layout()
    _fig


@app.cell
def _(mo):
    mo.md(r"""
    ## Predict, then reveal

    **Raise $\mu$ by 0.05.** What happens to the option's price, to its expected
    payoff and to its expected growth rate? Decide, then open the answer.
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
    option_growth_rate,
    rate,
    strike,
    volatility,
):
    def _expected_payoff(growth):
        return np.exp(growth * HORIZON) * black_scholes_call(
            SPOT, strike, growth, volatility, HORIZON
        )

    def _rate_of(growth):
        return option_growth_rate(SPOT, strike, rate, growth, volatility, HORIZON)

    mo.accordion(
        {
            "Show the answer": mo.md(
                rf"""
                - **Price:** unchanged at {exact_price:.3f}.
                - **Expected payoff:** rises from {_expected_payoff(drift):.3f} to
                  {_expected_payoff(drift + 0.05):.3f}.
                - **Expected growth rate:** rises from {_rate_of(drift):.1%} to
                  {_rate_of(drift + 0.05):.1%}.

                The bigger payoff is exactly offset by heavier discounting: the
                growth-optimal portfolio grows faster too. This assumes the share
                price today stays at {SPOT:.0f}.
                """
            )
        }
    )


@app.cell
def _(mo):
    mo.md(r"""
    ## Summary

    - In the real world, discounting at $r$ gives the wrong price: each asset is
      expected to grow at its own rate.
    - Dividing by the growth-optimal portfolio handles all of them at once:
      $V_0 = \mathbb{E}^{\mathbb{P}}[\text{payoff} / \Pi^*_T]$.
    - In this model it agrees exactly with risk-neutral pricing. The two can differ
      in more general models, where no risk-neutral measure need exist.
    - In practice $\mu$ is very hard to estimate. The price does not depend on it,
      but the portfolio $\Pi^*$ does, so it has to be used consistently in both
      the outcomes and the deflator.
    """).callout(kind="info")


@app.cell
def _(mo):
    mo.md(r"""
    *References: E. Platen and D. Heath, A Benchmark Approach to Quantitative
    Finance, Springer, 2006; J. B. Long, "The numeraire portfolio", Journal of
    Financial Economics 26, 1990.*
    """)


if __name__ == "__main__":
    app.run()
