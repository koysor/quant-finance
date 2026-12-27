# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a quantitative finance educational repository that demonstrates Python implementations of financial models through interactive Streamlit web applications. The project contains four main applications:

1. **Quantitative Finance App** (`app_quant_finance/`) - Educational content covering stochastic processes, Greeks, volatility modelling, risk management, and mathematical finance concepts
2. **Options App** (`app_options/`) - Focused on options pricing models including binomial trees, Black-Scholes, and option payoffs
3. **Fixed Income App** (`app_fixed_income/`) - Fixed income markets: a gilt and Treasury bond calculator, zero curves and credit spreads, and the US Treasury yield curve from live FRED data
4. **Portfolio Management App** (`app_portfolio_management/`) - Modern Portfolio Theory, CAPM, and alpha analysis

## Architecture

The codebase follows a modular structure:

- **`app_quant_finance/`** - Main Streamlit app for quantitative finance concepts
  - `quantitative_finance.py` - Main entry point
  - `pages/` - Individual Streamlit pages for different topics (Greeks, Black-Scholes, volatility, etc.)

- **`app_options/`** - Streamlit app focused on options
  - `options.py` - Main entry point
  - `pages/` - Options-specific pages (binomial model, option payoffs, put-call parity, volatility spreads)

- **`app_fixed_income/`** - Streamlit app for fixed income and bonds
  - `fixed_income.py` - Main entry point
  - `pages/` - Bond calculator (`quant_finance.pricing.bond`), curves and spreads (`quant_finance.pricing.spread`, with live Bank of England and FRED curves) and Treasury yield curve (live data from FRED via `quant_finance.rates`)

- **`app_portfolio_management/`** - Streamlit app for portfolio management
  - `portfolio_management.py` - Main entry point
  - `pages/` - MPT, CAPM, and alpha analysis pages

- **`src/quant_finance/`** - Installable library; put reusable calculations here, not in pages
  - `pricing/` - Pricing models, Greeks, implied volatility and no-arbitrage relationships (`black_scholes`, `binomial`, `parity`), gilt and Treasury bond pricing and risk (`bond`), and credit spreads over a zero curve (`spread`)
  - `options/` - Option and multi-leg strategy payoffs
  - `portfolio/` - Modern Portfolio Theory and CAPM (`mpt`, `capm`)
  - `stochastic/` - Simulated paths (GBM, Wiener process, random walk)
  - `rates/` - Zero curves and bootstrapping (`curve`), the Bank of England gilt curve (`gilt`), and US Treasury par yields from FRED (`treasury`); no DuckDB or yfinance, so apps can use it without loading them
  - `data_ingestion/` - Data fetching package with caching (DuckDB), rate limiting, and retry logic; provides `EquityFetcher`, `OptionsFetcher`, `FixedIncomeFetcher`

- **`projects/`** - Portfolio projects; see `projects/README.md` for the required structure and write-up

- **`notebooks/`** - Marimo notebooks published to GitHub Pages (GBM, distributions); they run in the browser, so they can only import `marimo`, `numpy`, `pandas`, `matplotlib`, `scipy` and `sympy` (no `quant_finance`, no data fetching), and `tests/test_notebooks.py` enforces this
  - `local/` - Notebooks that fetch live data or use `quant_finance`; not published. Import from `quant_finance` in one cell, create a single instance of each fetcher needed (`EquityFetcher`, `OptionsFetcher`, `FixedIncomeFetcher`; API in `src/quant_finance/data_ingestion/README.md`), give each fetch its own name (e.g. `df_tsla`), and add a row with its `uv run marimo edit` command to the local table in `notebooks/README.md`
  - New published notebooks: use the `new-notebook` skill; general marimo rules are in the shared `koysor-skills:marimo-helper` skill (from `repo-tools`)

- **`tests/`** - pytest suite for the library. Besides example-based tests, `test_pricing_properties.py` and `test_portfolio_properties.py` use Hypothesis to check relationships that must hold for every input (no-arbitrage bounds, parity, put-call symmetry, scaling, convexity, the Black-Scholes PDE, the implied density), and `test_numerical_convergence.py` checks published reference values (Haug), the binomial tree's 1/n convergence and Monte Carlo against Black-Scholes. A new model should get the same three kinds of test: reference values from an independent source, properties, and convergence for anything numerical. Scale tolerances to the size of the inputs, and seed every random test

- **`docs/`** + `zensical.toml` - Library docs, built with Zensical and mkdocstrings, published at https://koysor.github.io/quant-finance/docs/ by `deploy-marimo.yml`. One page per module: the model, its assumptions, formulas in LaTeX (`\( \)` inline, `\[ \]` display) and references as footnotes, then `::: quant_finance.<module>` for the API generated from the docstrings. Add or update the page when you add or change a model. Build with `scripts/build_docs.sh`, which CI runs: it runs `zensical build --strict` and also fails on griffe warnings about docstrings or missing annotations, which Zensical's strict mode only prints. Preview with `uv run --group docs zensical serve`. Output goes to `site/` (ignored); the Pages workflow copies it to `_site/docs/`

- **Notation guide** - `maths-python/docs/notation.md` (in the sibling `maths-python` repo) is the guide to all mathematical notation used in maths-python, quant-finance and a private study-notes repo. **Every code change in this repo must check it.** If the change adds a symbol, removes the last use of one, or gives a symbol a new meaning (in code, docstrings, `docs/`, app pages or notebooks), update the guide in a separate commit in `maths-python`. If nothing changed, say so when reporting the change. `docs/conventions.md` stays the source for units and the scaling of the Greeks, and the guide must agree with it. Both repos are public, so never name the private repo in either

## Development Commands

### Running Applications
On Windows, run the launch scripts through Git Bash; [LAUNCH_README.md](LAUNCH_README.md) has a PowerShell command for each.

```bash
# Quantitative Finance Streamlit app
./launch_quantfinance_streamlit_app.sh
# or manually:
uv run streamlit run app_quant_finance/quantitative_finance.py

# Options Streamlit app
./launch_options_streamlit_app.sh
# or manually:
uv run streamlit run app_options/options.py

# Fixed Income Streamlit app
./launch_fixed_income_streamlit_app.sh
# or manually:
uv run streamlit run app_fixed_income/fixed_income.py

# Portfolio Management Streamlit app
./launch_portfolio_management_streamlit_app.sh
# or manually:
uv run streamlit run app_portfolio_management/portfolio_management.py
```

### Code Quality
```bash
# Format code
uv run ruff format .

# Lint code
uv run ruff check .

# Format and lint checks (match CI)
uv run ruff format --check .
uv run ruff check .

# Type check the library (matches CI)
uv run mypy src/quant_finance

# Pre-commit hooks (automatically run ruff check and ruff format on commit)
uv run pre-commit install        # Setup hooks (already done)
uv run pre-commit run --all-files  # Run hooks manually on all files
```

### CI/CD
- **GitHub Actions** workflows:
  - `code-quality.yml` - Validates ruff formatting, ruff linting and mypy types, and builds the docs with `scripts/build_docs.sh`, on push/PR
  - `tests.yml` - Runs pytest; called by `deploy-ec2.yml`
  - `deploy-ec2.yml` - On push/PR, runs `tests.yml`, then builds Docker images and (not for PRs) deploys to EC2; a failing test stops the build and deploy
  - `deploy-marimo.yml` - Exports marimo notebooks to WASM, builds the library docs into `/docs/`, and deploys both to GitHub Pages
  - `ec2-disk-report.yml` - Manual only: read-only disk usage report for the EC2 host (filesystems, Docker, journal, largest directories)
  - `ec2-disk-cleanup.yml` - Manual only: trims the systemd journal and caps it at 100M, clears the dnf cache, and removes unused Docker volumes except `caddy_data`
- **Pre-commit hooks** - Local code quality enforcement (detect-secrets, ruff check, ruff format)

### Environment
- Python 3.14 required (see `.python-version`)
- Virtual environment in `.venv/`
- Dependencies managed via `pyproject.toml` with uv lock file

## Key Dependencies

### Data and Numerical Processing

- **numpy** - Fundamental numerical computing library (transitive dependency via scipy/pandas)
  - Array operations for price simulations and time series
  - Random number generation for Monte Carlo methods
  - Linear algebra for portfolio optimisation
  - Statistical functions for financial metrics

- **pandas** - Data manipulation and analysis
  - DataFrame structures for financial time series data
  - Date/time handling for market data
  - Rolling window calculations for moving averages and volatility
  - Data cleaning and transformation for market data feeds

- **scipy** - Scientific computing and advanced numerical methods
  - `scipy.stats` - Statistical distributions (normal, log-normal) for option pricing and VaR
  - `scipy.optimize` - Optimisation algorithms for portfolio weights and implied volatility
  - `scipy.interpolate` - Yield curve interpolation for fixed income
  - `scipy.integrate` - Numerical integration for pricing models

- **duckdb** - Embedded analytical database
  - In-process OLAP database for efficient data queries
  - SQL interface for financial data analysis
  - Columnar storage optimised for analytical workloads

### Market Data

- **yfinance** - Yahoo Finance market data API
  - Historical price data retrieval
  - Real-time quotes for stocks, ETFs, and indices
  - Fundamental data for equities

### Visualisation

- **matplotlib** - Plotting and visualisations
  - Financial charts (price series, payoff diagrams)
  - Distribution plots for risk analysis
  - Surface plots for volatility surfaces

- **networkx** - Graph theory library
  - Binomial tree visualisation for options pricing
  - Tree structure representation for discrete models

- **streamlit** - Web application framework
  - Interactive dashboards for financial models
  - Real-time parameter adjustment via widgets
  - Built-in charting capabilities

### Development and Notebooks

- **jupyter** / **marimo** - Interactive notebook environments
- **pytest** - Testing framework
- **mypy** - Static type checking for `src/quant_finance/`
- **ruff** - Formatting (`ruff format`, Black-compatible style) and linting
- **pre-commit** - Git hooks for code quality (auto-runs ruff on commit)

## Code Patterns

- Each Streamlit page follows a similar pattern:
  - Import streamlit and required libraries
  - Set page config with wide layout
  - Add markdown headers and explanatory text
  - Include mathematical formulations using LaTeX
  - Provide interactive examples and visualisations

- Pages import models and formulae from `quant_finance` rather than defining them, so they can be tested; plotting, widgets and one-line statistics stay in the page
- Pages are educational-focused, combining theory with practical Python implementations
- Mathematical concepts are explained with both LaTeX formulations and code examples

<h2>Language and Spelling</h2>

**Always use British English spelling** in all code, comments, docstrings, and documentation. Common examples:

| American (avoid) | British (use) |
|------------------|---------------|
| behavior | behaviour |
| color | colour |
| optimize | optimise |
| realize | realise |
| analyze | analyse |
| center | centre |
| modeling | modelling |
| visualize | visualise |
| initialize | initialise |
| normalize | normalise |