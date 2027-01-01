import matplotlib.pyplot as plt
import numpy as np
import streamlit as st

from quant_finance.stochastic.paths import gbm_paths

# About 16 MB per (paths, steps) float64 array
MAX_SIMULATED_POINTS = 2_000_000

st.set_page_config(
    page_title="Monte Carlo Simulation - Stock Price Random Walk",
    page_icon="📊",
    layout="wide",
)
st.header("Monte Carlo Simulation - Stock Price Random Walk")

st.write(
    "Monte Carlo simulation uses random sampling to model the probability of different outcomes in financial markets. "
    "For stock prices, we simulate multiple possible price paths using geometric Brownian motion."
)

with st.expander("Terms used on this page"):
    st.markdown(
        r"""
- **Geometric Brownian motion**: a model in which the percentage change in the price has a steady average plus random noise
- **Drift / volatility**: the expected yearly return / how much returns vary, as a yearly standard deviation
- **Log-return**: the logarithm of the new price divided by the old one
- **Normal / lognormal**: the bell-curve distribution / a quantity whose logarithm is normal
- **Value at Risk (VaR)**: a loss that is exceeded only rarely, for example in 5% of cases
- **Standard error / confidence interval**: how far an estimate from random samples is likely to be from the truth / a range built to contain the true value 95 times in 100
- **Option / derivative**: a right to buy or sell at a fixed price / any contract whose value depends on another price
"""
    )


st.markdown("#### Geometric Brownian Motion Model")

st.write(
    "Stock prices are commonly modelled using geometric Brownian motion, which assumes that log-returns "
    "are normally distributed, so prices are lognormal and can never fall below zero. The stock price "
    "evolution is given by:"
)

latex_code = r"""
dS_t = \mu S_t dt + \sigma S_t dW_t
"""
st.code(latex_code, language="latex")
st.latex(latex_code)

st.write("Where:")
st.write("- $S_t$ is the stock price at time $t$")
st.write("- $\\mu$ is the expected return (drift)")
st.write("- $\\sigma$ is the volatility")
st.write("- $dW_t$ is a Wiener process (random walk)")

st.write("The discrete approximation for simulation is:")
latex_discrete = r"""
S_{t+\Delta t} = S_t \exp\left((\mu - \frac{\sigma^2}{2})\Delta t + \sigma \sqrt{\Delta t} Z\right)
"""
st.latex(latex_discrete)
st.write("Where $Z \\sim N(0,1)$ is a standard normal random variable.")

st.markdown("#### Interactive Monte Carlo Simulation")


col1, col2 = st.columns(2)

with col1:
    # Input parameters
    S0 = st.number_input(
        "Initial Stock Price (£)", min_value=1.0, value=100.0, step=1.0
    )
    mu = st.number_input(
        "Expected Annual Return (μ)",
        min_value=-1.0,
        max_value=1.0,
        value=0.1,
        step=0.01,
        format="%.3f",
    )
    sigma = st.number_input(
        "Annual Volatility (σ)",
        min_value=0.01,
        max_value=2.0,
        value=0.2,
        step=0.01,
        format="%.3f",
    )

with col2:
    T = st.number_input(
        "Time Horizon (Years)", min_value=0.1, max_value=5.0, value=1.0, step=0.1
    )
    n_steps = st.number_input(
        "Number of Time Steps", min_value=50, max_value=1000, value=252, step=1
    )
    # Cap paths x steps so the simulated prices (8 bytes each, plus the
    # random draws) stay well inside the app container's memory limit
    max_simulations = min(10_000, MAX_SIMULATED_POINTS // n_steps)
    n_simulations = st.number_input(
        "Number of Simulations",
        min_value=1,
        max_value=max_simulations,
        value=min(1000, max_simulations),
        step=100,
        help=f"Up to {max_simulations:,} at {n_steps} time steps: paths × steps "
        f"is capped at {MAX_SIMULATED_POINTS:,} to limit memory use.",
    )

# Generate Monte Carlo simulations
if st.button("Run Monte Carlo Simulation"):
    # Time parameters
    t = np.linspace(0, T, n_steps + 1)

    rng = np.random.default_rng(42)  # For reproducibility

    # Simulate price paths
    prices = gbm_paths(S0, mu, sigma, T, n_steps, n_simulations, rng)

    # Create visualisation
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 6))

    # Plot 1: Sample of price paths
    sample_size = min(100, n_simulations)
    sample_indices = rng.choice(n_simulations, sample_size, replace=False)

    for idx in sample_indices:
        ax1.plot(t, prices[idx, :], alpha=0.3, linewidth=0.8, color="steelblue")

    # Highlight mean path
    mean_path = np.mean(prices, axis=0)
    ax1.plot(t, mean_path, color="red", linewidth=2, label="Mean Path")
    ax1.plot(
        t,
        S0 * np.exp(mu * t),
        color="green",
        linewidth=2,
        linestyle="--",
        label="Theoretical Mean",
    )

    ax1.set_xlabel("Time (Years)")
    ax1.set_ylabel("Stock Price (£)")
    ax1.set_title(
        f"Monte Carlo Stock Price Simulation\n({sample_size} sample paths shown)"
    )
    ax1.legend()
    ax1.grid(True, alpha=0.3)

    # Plot 2: Final price distribution
    final_prices = prices[:, -1]
    ax2.hist(
        final_prices,
        bins=50,
        alpha=0.7,
        color="lightblue",
        edgecolor="black",
        density=True,
    )
    ax2.axvline(
        np.mean(final_prices),
        color="red",
        linestyle="-",
        linewidth=2,
        label=f"Mean: £{np.mean(final_prices):.2f}",
    )
    ax2.axvline(
        np.median(final_prices),
        color="orange",
        linestyle="--",
        linewidth=2,
        label=f"Median: £{np.median(final_prices):.2f}",
    )

    ax2.set_xlabel("Final Stock Price (£)")
    ax2.set_ylabel("Probability Density")
    ax2.set_title(f"Distribution of Final Stock Prices\n(After {T} years)")
    ax2.legend()
    ax2.grid(True, alpha=0.3)

    plt.tight_layout()
    st.pyplot(fig)
    plt.close(fig)

    # Display statistics
    st.markdown("#### Simulation Results")

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("Mean Final Price", f"£{np.mean(final_prices):.2f}")
        st.metric("Median Final Price", f"£{np.median(final_prices):.2f}")

    with col2:
        st.metric("Standard Deviation", f"£{np.std(final_prices):.2f}")
        st.metric("Min Price", f"£{np.min(final_prices):.2f}")

    with col3:
        st.metric("Max Price", f"£{np.max(final_prices):.2f}")
        theoretical_mean = S0 * np.exp(mu * T)
        st.metric("Theoretical Mean", f"£{theoretical_mean:.2f}")

    # Monte Carlo error: the sample mean is itself a random estimate
    if n_simulations > 1:
        standard_error = np.std(final_prices, ddof=1) / np.sqrt(n_simulations)
        lower, upper = (
            np.mean(final_prices) - 1.96 * standard_error,
            np.mean(final_prices) + 1.96 * standard_error,
        )
        st.write(
            f"The simulated mean is an estimate with a standard error of £{standard_error:.2f} "
            f"(sample standard deviation / √n), so a 95% confidence interval for the true mean is "
            f"£{lower:.2f} to £{upper:.2f}. "
            + (
                "The theoretical mean lies inside it."
                if lower <= theoretical_mean <= upper
                else "The theoretical mean lies outside it, which happens in about 1 run in 20."
            )
            + " The error shrinks only as 1/√n: four times as many paths halves it."
        )
    else:
        st.write(
            "Run at least two simulations to estimate the error in the simulated mean."
        )

    # Risk metrics
    st.markdown("#### Risk Analysis")

    returns = (final_prices - S0) / S0
    prob_loss = np.sum(final_prices < S0) / n_simulations * 100
    # VaR is the loss from S0 at the given percentile of final prices
    var_95 = S0 - np.percentile(final_prices, 5)
    var_99 = S0 - np.percentile(final_prices, 1)

    col1, col2 = st.columns(2)

    with col1:
        st.metric("Probability of Loss", f"{prob_loss:.1f}%")
        st.metric(
            "Value at Risk (95%)",
            f"£{var_95:.2f}",
            help="The loss from the initial price over the time horizon that is "
            "exceeded in only 5% of simulations.",
        )

    with col2:
        st.metric(
            "Value at Risk (99%)",
            f"£{var_99:.2f}",
            help="The loss from the initial price over the time horizon that is "
            "exceeded in only 1% of simulations.",
        )
        st.metric("Expected Return", f"{np.mean(returns) * 100:.2f}%")

st.markdown("#### Summary")

st.write("""
**Monte Carlo Simulation Properties:**
- Each simulation generates random price paths based on the specified parameters
- The mean of all simulations converges to the theoretical expected value, with an error of order 1/√n
- Value at Risk estimated from the tail percentiles is noisier still, because few paths land in the tail
- Higher volatility creates wider distributions of final prices
- More simulations provide more accurate statistical estimates

**Risk Management Applications:**
- **Value at Risk (VaR):** Shows potential losses at different confidence levels
- **Scenario Analysis:** Understand range of possible outcomes
- **Portfolio Optimisation:** Compare risk-return profiles of different assets
- **Option Pricing:** Foundation for more complex derivatives pricing models
""")

st.caption(
    "Boyle, P.P. (1977). 'Options: A Monte Carlo Approach.' "
    "Journal of Financial Economics, 4(3), 323–338."
)
