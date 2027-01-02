# quant-finance

Python implementations of quantitative finance models: a tested pricing and market data library, with interactive Streamlit apps and browser-based notebooks built around it.

## Bond Pricing: Gilts and Treasuries

Price and yield, accrued interest, ex-dividend dates, DV01, duration and convexity, checked against 1,399 US Treasury auction prices and published UK gilt syndication results.

* [Bond calculator](https://koysor.duckdns.org/fixed-income/bond_calculator) (Streamlit app)
* [Bond price and yield, explained](https://koysor.github.io/quant-finance/bond_price_and_yield.html) (interactive notebook)
* [Formulae, conventions and validation](https://koysor.github.io/quant-finance/docs/pricing/bond/)

## Zero Curves and Credit Spreads

Gilt and Treasury zero curves from Bank of England and FRED data, and a bond's G-spread, Z-spread and spread DV01 against them, checked against QuantLib.

* [Curves and spreads](https://koysor.duckdns.org/fixed-income/curve_and_spreads) (Streamlit app)
* [Zero curves and credit spreads, explained](https://koysor.github.io/quant-finance/curve_and_spreads.html) (interactive notebook)
* [Curve method](https://koysor.github.io/quant-finance/docs/rates/curve/) and [spread definitions](https://koysor.github.io/quant-finance/docs/pricing/spread/)

## Repository Layout

| Path | Contents |
|------|----------|
| [`projects/`](projects/README.md) | Self-contained projects, each with a question, results and limitations |
| `src/quant_finance/` | Installable library: `pricing`, `options`, `volatility`, `portfolio`, `stochastic` and [`data_ingestion`](src/quant_finance/data_ingestion/README.md) |
| `app_*/` | Streamlit apps for quantitative finance, options, fixed income and portfolio management |
| `notebooks/` | Marimo notebooks exported to WebAssembly for GitHub Pages; `notebooks/local/` holds those that need live data |
| `tests/` | pytest suite covering the library, the Streamlit pages and the published notebooks |
| `docker/` | Container images and the production deployment configuration |

## Getting Started

```bash
uv sync                                # Install the library and its dependencies
uv run pytest tests/                   # Run the tests
uv run mypy src/quant_finance          # Check types
./launch_options_streamlit_app.sh      # Launch an app
```

On Windows, see [LAUNCH_README.md](LAUNCH_README.md) for running the launch scripts from PowerShell.

## New Here?

Read one feature from the calculation outwards. Black-Scholes is a good first one:

1. [`src/quant_finance/pricing/black_scholes.py`](src/quant_finance/pricing/black_scholes.py): the calculation, with the formulae in the docstrings.
2. [`tests/test_black_scholes.py`](tests/test_black_scholes.py): how it is used and what it must return.
3. [`app_quant_finance/pages/02_greeks_delta.py`](app_quant_finance/pages/02_greeks_delta.py): a short Streamlit page that imports it and draws it.
4. [`docs/pricing/black-scholes.md`](docs/pricing/black-scholes.md) and [`docs/conventions.md`](docs/conventions.md): the model, and the units used throughout.

The house rules are under "Code Standards" in [AGENTS.md](AGENTS.md). In short:

- Calculations go in `src/quant_finance/`, where they can be tested. Pages hold explanations, widgets and plots.
- Every function in the library is fully type hinted; `mypy` runs in strict mode.
- A long page has one `show_...()` function per section.
- Use British English.
- Before pushing, run what CI runs:

```bash
uv run ruff check . && uv run ruff format --check . && uv run mypy src/quant_finance && uv run pytest
```

## Key Technologies

### Data and Numerical Processing

| Library | Purpose |
|---------|---------|
| **NumPy** | Array operations, random number generation for Monte Carlo methods, linear algebra for portfolio optimisation |
| **pandas** | DataFrame structures for financial time series, rolling window calculations, data cleaning |
| **SciPy** | Statistical distributions for option pricing, optimisation for portfolio weights, yield curve interpolation |
| **DuckDB** | Embedded OLAP database for efficient analytical queries on financial data |

### Market Data and Visualisation

| Library | Purpose |
|---------|---------|
| **yfinance** | Historical price data, real-time quotes, and fundamental data from Yahoo Finance |
| **Matplotlib** | Financial charts, payoff diagrams, distribution plots, volatility surfaces |
| **NetworkX** | Graph visualisation for binomial tree option pricing models |
| **Streamlit** | Interactive web dashboards with real-time parameter adjustment |

### Development Tools

| Tool | Purpose |
|------|---------|
| **Jupyter / Marimo** | Interactive notebook environments for exploratory analysis |
| **pytest** | Testing framework for code quality |
| **mypy** | Static type checking for the library |
| **Ruff** | Code formatting and linting |
| **pre-commit** | Git hooks for automated code quality checks |

## Live Streamlit Applications

This project features several Streamlit applications, providing interactive access to various quantitative finance tools.

* **AWS EC2 Deployments:** The following applications are deployed on an AWS EC2 instance with HTTPS via Caddy reverse proxy.

  * **Quant Finance:** [https://koysor.duckdns.org/quant/](https://koysor.duckdns.org/quant/)
  * **Options:** [https://koysor.duckdns.org/options/](https://koysor.duckdns.org/options/)
  * **Fixed Income:** [https://koysor.duckdns.org/fixed-income/](https://koysor.duckdns.org/fixed-income/)
  * **Portfolio Management:** [https://koysor.duckdns.org/portfolio/](https://koysor.duckdns.org/portfolio/)
  * **Maths Python:** [https://koysor.duckdns.org/maths/](https://koysor.duckdns.org/maths/)

## App Availability Monitoring

Uptime and availability for all live Streamlit applications is tracked via UptimeRobot. View the current status and historical uptime at:

**Status Page:** [https://stats.uptimerobot.com/75Jq7PxIkL](https://stats.uptimerobot.com/75Jq7PxIkL)

## Interactive Marimo Notebooks

Interactive Python notebooks are available via GitHub Pages at **https://koysor.github.io/quant-finance/**

These notebooks run entirely in your browser using WebAssembly (no server required). Each one is published in two versions: **view** is a read-only page showing only the outputs and interactive widgets, and **edit code** shows the Python code and lets you change and re-run it (changes are kept only in your browser):

* Bond Price and Yield ([view](https://koysor.github.io/quant-finance/bond_price_and_yield.html) · [edit code](https://koysor.github.io/quant-finance/bond_price_and_yield-edit.html))
* Zero Curves and Credit Spreads ([view](https://koysor.github.io/quant-finance/curve_and_spreads.html) · [edit code](https://koysor.github.io/quant-finance/curve_and_spreads-edit.html))
* Asset Returns: From Random Walk to Geometric Brownian Motion ([view](https://koysor.github.io/quant-finance/random_walk_to_geometric_brownian_motion.html) · [edit code](https://koysor.github.io/quant-finance/random_walk_to_geometric_brownian_motion-edit.html))
* Distributions: Normal vs Lognormal ([view](https://koysor.github.io/quant-finance/distributions_normal_vs_lognormal.html) · [edit code](https://koysor.github.io/quant-finance/distributions_normal_vs_lognormal-edit.html))
* Itô's Lemma ([view](https://koysor.github.io/quant-finance/itos_lemma.html) · [edit code](https://koysor.github.io/quant-finance/itos_lemma-edit.html))
* Martingales ([view](https://koysor.github.io/quant-finance/martingales.html) · [edit code](https://koysor.github.io/quant-finance/martingales-edit.html))
* Real-World Pricing ([view](https://koysor.github.io/quant-finance/real_world_pricing.html) · [edit code](https://koysor.github.io/quant-finance/real_world_pricing-edit.html))
* Risk-Neutral Pricing ([view](https://koysor.github.io/quant-finance/risk_neutral_pricing.html) · [edit code](https://koysor.github.io/quant-finance/risk_neutral_pricing-edit.html))
* Simulate Geometric Brownian Motion Paths ([view](https://koysor.github.io/quant-finance/simulate_geometric_brownian_motion_paths.html) · [edit code](https://koysor.github.io/quant-finance/simulate_geometric_brownian_motion_paths-edit.html))
* Trinomial Walk ([view](https://koysor.github.io/quant-finance/trinomial_walk.html) · [edit code](https://koysor.github.io/quant-finance/trinomial_walk-edit.html))

Notebooks that fetch live market data can't run in the browser, so they are in `notebooks/local/`. Run one with:

```bash
uv run marimo edit notebooks/local/sp500_data_ingestion.py
```

Published notebooks may import only `marimo`, `numpy`, `pandas`, `matplotlib`, `plotly`, `scipy` and `sympy`; `tests/test_notebooks.py` checks this and runs each one. With Claude Code, `/new-notebook <name> <topic>` creates a new one following these rules.

## Pre-commit Hooks

This project uses [pre-commit](https://pre-commit.com/) to enforce code quality standards automatically before each commit.

### Configured Hooks

| Hook | Version | Purpose |
|------|---------|---------|
| **detect-secrets** | 1.5.0 | Prevents secrets from being committed to the repository |
| **Ruff** | 0.17.2 | Linting with auto-fix - catches errors and style issues |
| **Ruff Format** | 0.17.2 | Code formatting (Black-compatible style) - ensures consistent Python style |
| **mypy** | from `uv.lock` | Strict type checking of `src/quant_finance` |

### Installation

To install the pre-commit hooks locally:

```bash
# Install the hooks (one-time setup)
uv run pre-commit install
```

### Usage

Once installed, hooks run automatically on `git commit`. You can also run them manually:

```bash
# Run on staged files only
uv run pre-commit run

# Run on all files in the repository
uv run pre-commit run --all-files

# Run a specific hook
uv run pre-commit run ruff-format --all-files
```

### Skipping Hooks

In rare cases where you need to bypass the hooks (not recommended):

```bash
git commit --no-verify -m "commit message"
```