# AGENTS.md

Guidance for AI coding agents (Claude Code, Codex, GitHub Copilot, Gemini CLI) working with code in this repository. It is the only place for that guidance: `CLAUDE.md` and `GEMINI.md` only import this file, and `.github/copilot-instructions.md` only points to it, for the Copilot features that read nothing else. `tests/test_agent_instructions.py` enforces this.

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
  - The number at the start of each file name sets the sidebar order; Streamlit leaves it out of the label and the address, so links stay the same
  - `option_pages.py` - What the Black-Scholes and Greek pages share: their reading order, the inputs carried from page to page and the previous and next links

- **`app_options/`** - Streamlit app focused on options
  - `options.py` - Main entry point
  - `pages/` - Options-specific pages (binomial model, option payoffs, put-call parity, volatility spreads, volatility smile and volatility surface; the last two read published files from `VOLATILITY_DATA_DIR`)

- **`app_fixed_income/`** - Streamlit app for fixed income and bonds
  - `fixed_income.py` - Main entry point
  - `pages/` - Bond calculator (`quant_finance.pricing.bond`), curves and spreads (`quant_finance.pricing.spread`, with live Bank of England and FRED curves) and Treasury yield curve (live data from FRED via `quant_finance.rates`)

- **`app_portfolio_management/`** - Streamlit app for portfolio management
  - `portfolio_management.py` - Main entry point
  - `pages/` - MPT, CAPM, and alpha analysis pages

- **`src/quant_finance/`** - Installable library; put reusable calculations here, not in pages
  - `pricing/` - Pricing models, Greeks, implied volatility and no-arbitrage relationships (`black_scholes`, `binomial`, `parity`), gilt and Treasury bond pricing and risk (`bond`), and credit spreads over a zero curve (`spread`)
  - `options/` - Option and multi-leg strategy payoffs
  - `volatility/` - Implied volatility smiles from a day's option quotes, with forwards from put-call parity (`chain`), interpolated surfaces (`surface`) and a command that saves them for the options app (`publish`)
  - `portfolio/` - Modern Portfolio Theory and CAPM (`mpt`, `capm`)
  - `stochastic/` - Simulated paths (GBM, Wiener process, random walk)
  - `rates/` - Zero curves and bootstrapping (`curve`), the Bank of England gilt curve (`gilt`), and US Treasury par yields from FRED (`treasury`); no DuckDB or yfinance, so apps can use it without loading them
  - `data_ingestion/` - Data fetching package with caching (DuckDB), rate limiting, and retry logic; provides `EquityFetcher`, `OptionsFetcher`, `FixedIncomeFetcher`, `snapshot` (a command that saves whole option chains to Parquet), and `optionsdx` (a command that converts bought or downloaded end-of-day option history to Parquet)

- **`projects/`** - Portfolio projects; see `projects/README.md` for the required structure and write-up

- **`notebooks/`** - Marimo notebooks published to GitHub Pages (GBM, distributions); they run in the browser, so they can only import `marimo`, `numpy`, `pandas`, `matplotlib`, `plotly`, `scipy` and `sympy` (no `quant_finance`, no data fetching), and `tests/test_notebooks.py` enforces this
  - `local/` - Notebooks that fetch live data or use `quant_finance`; not published. Import from `quant_finance` in one cell, create a single instance of each fetcher needed (`EquityFetcher`, `OptionsFetcher`, `FixedIncomeFetcher`; API in `src/quant_finance/data_ingestion/README.md`), give each fetch its own name (e.g. `df_tsla`), and add a row with its `uv run marimo edit` command to the local table in `notebooks/README.md`
  - **Whenever you create a published notebook, by any route, add it to the relevant card in `landing/index.html`**, following "Landing page" in `.claude/skills/new-notebook/SKILL.md`; update or remove its links when a notebook is renamed or deleted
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

# Type check the library and the pages (matches CI)
uv run mypy src/quant_finance
uv run mypy --check-untyped-defs app_*/

# Pre-commit hooks (run detect-secrets, ruff and mypy on commit)
uv run pre-commit install        # Setup hooks (already done)
uv run pre-commit run --all-files  # Run hooks manually on all files
```

### Docker

`docker/README.md` covers images and deployment. `docker/snapshot/README.md` covers the daily option chain snapshot on the EC2 host, which is installed by hand. To run all four apps locally (ports 8501 to 8504, under `/quant/`, `/options/`, `/fixed-income/` and `/portfolio/`):

```bash
docker build -f docker/Dockerfile.base -t quant-finance-base .   # the apps build on this
docker compose -f docker/docker-compose.yml up --build
```

### CI/CD
- **GitHub Actions** workflows:
  - `code-quality.yml` - Validates ruff formatting, ruff linting and mypy types (library and pages), and builds the docs with `scripts/build_docs.sh`, on push/PR
  - `tests.yml` - Runs pytest with coverage (the build fails below 70%); called by `deploy-ec2.yml`
  - `deploy-ec2.yml` - On push/PR, runs `tests.yml`, then builds Docker images, starts each one and runs its pages (`docker/smoke_pages.py`), and (not for PRs) deploys to EC2 with `docker/deploy.sh`, rolling back if a health check fails; a failing test or image stops the deploy. A push to `main` that changes only notebooks, the library docs (`docs/`, `zensical.toml`, `scripts/build_docs.sh`), tests or Markdown is not deployed
  - `deploy-marimo.yml` - Exports marimo notebooks to WASM, builds the library docs into `/docs/`, and deploys both to GitHub Pages, with the hand-written `landing/index.html` as the front page (`tests/test_landing_page.py` checks its links). On a push to `main` it runs only when the notebooks, `landing/`, `docs/`, `src/`, the docs or dependency files, or the workflow change
  - `uptime.yml` - Every 30 minutes, requests the public URLs and fails if one is down
  - `ec2-disk-report.yml` - Manual only: read-only disk usage report for the EC2 host (filesystems, Docker, journal, largest directories)
  - `ec2-disk-cleanup.yml` - Manual only: trims the systemd journal and caps it at 100M, clears the dnf cache, and removes unused Docker volumes except `caddy_data` and `caddy_logs`
- **Pre-commit hooks** - Local code quality enforcement (detect-secrets, ruff check, ruff format, mypy on the library and the pages)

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

## Code Standards

These apply to all new code and to any code you change. The reader to write for is a junior developer seeing the file for the first time.

### Everywhere

- Name things for what they are in the finance or the maths. Give a number with a meaning a named constant (`RATE = 0.05`), unless it is the default of the widget that sets it
- Keep each function to one job, and prefer a function, a lookup or a `dataclass` to a copied block or a long `if`/`elif` chain
- Use modern Python 3.14: `list[int]`, `X | None`, `type` aliases, `def f[T](...)`
- Comments explain why, not what. Delete unused code rather than commenting it out
- Fix the cause of a lint or type error. A `# noqa` or `# type: ignore` names its rule and says why

### Library (`src/quant_finance/`)

- Every function and method has full type hints, including the return; `mypy` runs in strict mode
- Every public module, class and function has a docstring in Google style (`Args:`, `Returns:`, `Raises:`) that gives units, and the formula where there is one
- Follow `docs/conventions.md` for units, broadcasting and edge cases: raise `ValueError` for input that makes no sense, and never return a silently wrong number
- Catch the narrowest exception that can happen. Use `logging`, not `print`, except in a method whose job is to print
- New behaviour and every bug fix comes with a test in `tests/` (see the testing notes under Architecture)

### Streamlit pages (`app_*/pages/`)

- Pages type check with `mypy --check-untyped-defs`; every function has type hints and a docstring
- Order: imports, `st.set_page_config(layout="wide", page_icon=...)`, constants, helper functions, then the page itself
- A short page runs top to bottom. A page with several sections or tabs puts each in its own `show_<section>()` function with a one-line docstring, and calls them in order at the bottom
- Calculations come from `quant_finance`, so they can be tested; plotting, widgets and one-line statistics stay in the page
- Draw repeated charts with one helper function
- **Every new or updated page explains every term and symbol it introduces.** Write for a reader who knows neither the finance nor the maths. Each page has an expander near the top whose label starts with "Terms" (the Black-Scholes and Greek pages share `show_terms()` in `option_pages.py`). When you add or change page text, a chart or a widget, check each term in it: explain it where it first appears or add it to that box, and remove entries the page no longer uses. `tests/test_page_conventions.py` checks that the box exists; only reading the page shows that it is complete
- Explain the concept in plain English, give the formulae in LaTeX (in an expander if long), and cite sources in `st.caption()`
- When restructuring a page without meaning to change it, check that it renders the same before and after

### Documentation

Update the documentation in the same change as the code: the docstring, the page in `docs/`, `src/quant_finance/data_ingestion/README.md` for that package, `README.md` and this file. Check that commands and code examples in Markdown still work.

### Before finishing

Run what CI runs and fix every failure:

```bash
uv run ruff format .
uv run ruff check .
uv run mypy src/quant_finance
uv run mypy --check-untyped-defs app_*/
uv run pytest
scripts/build_docs.sh   # if you changed the library or docs/
```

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