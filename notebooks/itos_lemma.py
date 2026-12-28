import marimo

__generated_with = "0.26.1"
app = marimo.App(width="full")


@app.cell
def _():
    import marimo as mo
    import matplotlib.pyplot as plt
    import numpy as np
    import sympy as sp

    return mo, np, plt, sp


@app.cell
def _():
    HORIZON = 1.0  # years
    FINE_STEPS = 2**14
    SIGMA = 0.5  # volatility used in the exponential examples
    return FINE_STEPS, HORIZON, SIGMA


@app.cell
def _(mo):
    mo.md(r"""
    # Itô's lemma

    Ordinary calculus has a chain rule for finding how a function changes. It
    fails when the function is driven by a random walk, because the walk is so
    jagged that its squared movements do not fade away. **Itô's lemma** is the
    corrected chain rule. It sits underneath the Black–Scholes equation and most
    models of prices and interest rates.

    You will see where the extra term comes from, apply the lemma to a function
    of your choice, and check it on a simulated path.
    """)


@app.cell
def _(mo):
    mo.vstack(
        [
            mo.md(r"""
            ## 1. Squared steps do not disappear
            """),
            mo.md(r"""
            **Notation**

            | Symbol | Meaning |
            |:---|:---|
            | $t$, $T$ | Time, and the final time (here 1 year) |
            | $W_t$ | Brownian motion: a continuous random walk that starts at 0 |
            | $n$ | Number of equal time steps |
            | $\Delta t$ | Length of one step, $T / n$ ($\Delta$, capital delta) |
            | $\Delta W$ | Change in $W$ over one step: Normal, mean 0, variance $\Delta t$ |
            | $\sum$ | Add up over all the steps |
            """).callout(kind="info"),
            mo.md(r"""
            Cut the time into $n$ steps, square the change over each and add them.
            For a smooth curve this sum shrinks to 0 as the steps get smaller. For
            Brownian motion it settles on the **time elapsed**:

            $$\sum (\Delta W)^2 \to T \quad \text{as} \quad n \to \infty$$

            Choose the number of steps.
            """),
        ]
    )


@app.cell
def _(mo):
    steps_dropdown = mo.ui.dropdown(
        options={f"{2**k:,}": 2**k for k in range(4, 15, 2)},
        value="256",
        label="Number of steps $n$",
    )
    seed_slider = mo.ui.slider(1, 50, step=1, value=7, label="Random path")
    mo.vstack([steps_dropdown, seed_slider])
    return seed_slider, steps_dropdown


@app.cell
def _(FINE_STEPS, HORIZON, np, seed_slider):
    # One very fine path; coarser steps sample the same path less often
    _increments = np.random.default_rng(seed_slider.value).normal(
        0.0, np.sqrt(HORIZON / FINE_STEPS), FINE_STEPS
    )
    fine_times = np.linspace(0.0, HORIZON, FINE_STEPS + 1)
    fine_path = np.concatenate([[0.0], _increments.cumsum()])
    return fine_path, fine_times


@app.cell
def _(FINE_STEPS, HORIZON, fine_path, fine_times, np, plt, steps_dropdown):
    _stride = FINE_STEPS // steps_dropdown.value
    _times = fine_times[::_stride]
    _path = fine_path[::_stride]
    _smooth = np.sin(2 * np.pi * _times / HORIZON)
    _fig, _axes = plt.subplots(1, 2, figsize=(12, 4.5))
    _axes[0].plot(_times, _path, label="Brownian motion")
    _axes[0].plot(_times, _smooth, label="A smooth curve")
    _axes[0].set(title="Two functions of time", xlabel="Time", ylabel="Value")
    for _values, _label in ((_path, "Brownian motion"), (_smooth, "A smooth curve")):
        _squares = np.concatenate([[0.0], np.cumsum(np.diff(_values) ** 2)])
        _axes[1].plot(_times, _squares, label=_label)
    _axes[1].plot(fine_times, fine_times, "k--", label="Time elapsed")
    _axes[1].set(title="Running sum of squared changes", xlabel="Time")
    for _ax in _axes:
        _ax.legend()
    _fig.tight_layout()
    _fig


@app.cell
def _(mo):
    mo.vstack(
        [
            mo.md(r"""
            ## 2. The lemma
            """),
            mo.md(r"""
            **Notation**

            | Symbol | Meaning |
            |:---|:---|
            | $F(W_t, t)$ | A smooth function of the Brownian motion and time |
            | $dW$, $dt$ | Very small changes in $W$ and in time |
            | $\frac{\partial F}{\partial W}$ | Partial derivative: how fast $F$ changes with $W$, holding $t$ fixed |
            | $\frac{\partial^2 F}{\partial W^2}$ | The derivative of that derivative: the curvature of $F$ in $W$ |
            """).callout(kind="info"),
            mo.md(r"""
            Expand $F$ with Taylor's theorem and keep every term as large as $dt$:

            $$dF = \frac{\partial F}{\partial t} dt + \frac{\partial F}{\partial W} dW +
            \frac{1}{2} \frac{\partial^2 F}{\partial W^2} (dW)^2$$

            Section 1 says that squared steps add up to the time elapsed, written
            $(dW)^2 = dt$. So

            $$dF = \left( \frac{\partial F}{\partial t} +
            \frac{1}{2} \frac{\partial^2 F}{\partial W^2} \right) dt +
            \frac{\partial F}{\partial W} dW$$

            The first bracket is the **drift** and the factor on $dW$ is the
            **diffusion**. The ordinary chain rule misses
            $\frac{1}{2} \frac{\partial^2 F}{\partial W^2} dt$.
            """),
        ]
    )


@app.cell
def _(SIGMA, mo, sp):
    w_symbol, t_symbol = sp.symbols("W t")
    _sigma = sp.Rational(str(SIGMA))
    functions = {
        "W²": w_symbol**2,
        "W³": w_symbol**3,
        "W² - t": w_symbol**2 - t_symbol,
        "t W": t_symbol * w_symbol,
        "sin W": sp.sin(w_symbol),
        "exp(0.5 W)": sp.exp(_sigma * w_symbol),
        "exp(0.5 W - 0.125 t)": sp.exp(_sigma * w_symbol - _sigma**2 * t_symbol / 2),
    }
    function_dropdown = mo.ui.dropdown(
        options=list(functions), value="W²", label="Function $F(W, t)$"
    )
    function_dropdown
    return function_dropdown, functions, t_symbol, w_symbol


@app.cell
def _(mo, sp):
    def apply_ito(function, brownian, time):
        """Find the drift and diffusion of a function of Brownian motion.

        Parameters
        ----------
        function : sympy.Expr
            F(W, t).
        brownian, time : sympy.Symbol
            The symbols standing for W and t.

        Returns
        -------
        tuple of sympy.Expr
            The coefficients of dt and of dW.
        """
        first = sp.diff(function, brownian)
        second = sp.diff(function, brownian, 2)
        drift = sp.simplify(sp.diff(function, time) + second / 2)
        return drift, first

    mo.show_code()
    return (apply_ito,)


@app.cell
def _(apply_ito, function_dropdown, functions, mo, sp, t_symbol, w_symbol):
    chosen_function = functions[function_dropdown.value]
    ito_drift, ito_diffusion = apply_ito(chosen_function, w_symbol, t_symbol)
    mo.md(
        f"$$F = {sp.latex(chosen_function)}$$\n\n"
        f"$$dF = \\left({sp.latex(ito_drift)}\\right) dt "
        f"+ \\left({sp.latex(ito_diffusion)}\\right) dW$$"
    )
    return (chosen_function,)


@app.cell
def _(mo):
    mo.md(r"""
    ## 3. Check it on a path

    Start from $F(0, 0)$ and add up the small changes predicted by each rule along
    the path of section 1, using the values at the **start** of each step. Then
    compare with $F$ itself.
    """)


@app.cell
def _(mo, np, sp):
    def rebuild(function, brownian, time, path, times):
        """Rebuild F along a path from its small changes.

        Parameters
        ----------
        function : sympy.Expr
            F(W, t).
        brownian, time : sympy.Symbol
            The symbols standing for W and t.
        path, times : numpy.ndarray
            Brownian motion and the times at which it was observed.

        Returns
        -------
        tuple of numpy.ndarray
            The true values of F, the ordinary chain rule and Ito's lemma.
        """

        def evaluate(expression):
            values = sp.lambdify((brownian, time), expression, "numpy")(path, times)
            # A constant derivative comes back as a single number
            return np.broadcast_to(values, path.shape)

        exact = evaluate(function)
        first_order = evaluate(sp.diff(function, brownian))[:-1] * np.diff(path)
        first_order += evaluate(sp.diff(function, time))[:-1] * np.diff(times)
        curvature = evaluate(sp.diff(function, brownian, 2))[:-1] * np.diff(times) / 2
        chain_rule = exact[0] + np.concatenate([[0.0], first_order.cumsum()])
        ito = exact[0] + np.concatenate([[0.0], (first_order + curvature).cumsum()])
        return exact, chain_rule, ito

    mo.show_code()
    return (rebuild,)


@app.cell
def _(
    FINE_STEPS,
    chosen_function,
    fine_path,
    fine_times,
    plt,
    rebuild,
    steps_dropdown,
    t_symbol,
    w_symbol,
):
    _stride = FINE_STEPS // steps_dropdown.value
    _times = fine_times[::_stride]
    exact_values, chain_values, ito_values = rebuild(
        chosen_function, w_symbol, t_symbol, fine_path[::_stride], _times
    )
    _fig, _ax = plt.subplots(figsize=(10, 4.5))
    _ax.plot(_times, exact_values, color="black", linewidth=2, label="F itself")
    _ax.plot(_times, ito_values, "--", color="tab:green", label="Itô's lemma")
    _ax.plot(_times, chain_values, color="tab:red", label="Ordinary chain rule")
    _ax.set(title="Rebuilding F from its small changes", xlabel="Time", ylabel="F")
    _ax.legend()
    _fig.tight_layout()
    _fig
    return chain_values, exact_values, ito_values


@app.cell
def _(chain_values, exact_values, ito_values, mo, steps_dropdown):
    mo.md(
        f"Gap at the final time with {steps_dropdown.value:,} steps: "
        f"Itô's lemma **{exact_values[-1] - ito_values[-1]:.4f}**, "
        f"ordinary chain rule **{exact_values[-1] - chain_values[-1]:.4f}**. "
        "Raise the number of steps and see which gap closes."
    )


@app.cell
def _(mo):
    mo.vstack(
        [
            mo.md(r"""
            ## 4. Beyond Brownian motion
            """),
            mo.md(r"""
            **Notation**

            | Symbol | Meaning |
            |:---|:---|
            | $S$ | A process, such as a share price |
            | $A$, $B$ | Its drift and diffusion, which may depend on $S$ and $t$ |
            | $\mu$, $\sigma$ | Mu and sigma: drift rate and volatility of a share |
            | $\ln$ | Natural logarithm |
            """).callout(kind="info"),
            mo.md(r"""
            If $dS = A\,dt + B\,dW$, then $(dS)^2 = B^2 dt$ and

            $$dF = \left( \frac{\partial F}{\partial t} + A \frac{\partial F}{\partial S} +
            \frac{1}{2} B^2 \frac{\partial^2 F}{\partial S^2} \right) dt +
            B \frac{\partial F}{\partial S} dW$$

            For a share with $A = \mu S$ and $B = \sigma S$, taking $F = \ln S$ gives

            $$d(\ln S) = \left( \mu - \tfrac{1}{2}\sigma^2 \right) dt + \sigma\,dW$$

            The $-\frac{1}{2}\sigma^2$ is the Itô term. The notebook *Asset Returns:
            From Random Walk to Geometric Brownian Motion* follows this further.
            """),
        ]
    )


@app.cell
def _(mo):
    mo.md(r"""
    ## Predict, then reveal

    You make the time steps **far smaller**. Does the gap left by the ordinary
    chain rule, for the function you chose, shrink to 0? Decide, then open the
    answer.
    """)


@app.cell
def _(
    chosen_function,
    fine_path,
    fine_times,
    function_dropdown,
    mo,
    rebuild,
    t_symbol,
    w_symbol,
):
    _exact, _chain, _ito = rebuild(
        chosen_function, w_symbol, t_symbol, fine_path, fine_times
    )
    # The curvature term is exactly what separates the two rules
    _missing = _ito[-1] - _chain[-1]
    _curved = chosen_function.diff(w_symbol, 2) != 0
    _verdict = (
        f"""**No.** The gap tends to the missing term,
        $\\int \\frac{{1}}{{2}} \\frac{{\\partial^2 F}}{{\\partial W^2}} dt$
        (the sign $\\int$ means "add up continuously over time"). For
        $F$ = {function_dropdown.value} on this path it is about {_missing:.4f}.
        It can happen to be near 0 on a particular path, but not for a reason that
        smaller steps provide."""
        if _curved
        else f"""**Yes, for this function.** $F$ = {function_dropdown.value} has no
        curvature in $W$, so there is no Itô term and the two rules agree. Try
        W² to see them part."""
    )
    mo.accordion({"Show the answer": mo.md(_verdict)})


@app.cell
def _(mo):
    mo.md(r"""
    ## Summary

    - The squared changes of Brownian motion add up to the time elapsed:
      $(dW)^2 = dt$.
    - So a second-order term survives:
      $dF = \left( \frac{\partial F}{\partial t} +
      \frac{1}{2} \frac{\partial^2 F}{\partial W^2} \right) dt +
      \frac{\partial F}{\partial W} dW$.
    - The extra term is there whenever $F$ is curved in $W$.
    - A function with no drift is a candidate **martingale**, the subject of the
      *Martingales* notebook.
    """).callout(kind="info")


if __name__ == "__main__":
    app.run()
