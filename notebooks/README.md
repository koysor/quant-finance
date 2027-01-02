# Marimo notebooks

The browser-ready notebooks are published on [GitHub Pages](https://koysor.github.io/quant-finance/). They run in WebAssembly, so you can view and execute them without setting up a local environment.

Each notebook is published in two versions from the same source file. **View** is a read-only page showing only the outputs and interactive widgets. **Edit code** shows the Python code and lets you change and re-run it in the browser; changes are kept only in your browser.

| Notebook | View (read-only) | Code (editable) |
|----------|------------------|-----------------|
| Asset Returns: From Random Walk to Geometric Brownian Motion | [View](https://koysor.github.io/quant-finance/random_walk_to_geometric_brownian_motion.html) | [Edit code](https://koysor.github.io/quant-finance/random_walk_to_geometric_brownian_motion-edit.html) |
| Bond Price and Yield | [View](https://koysor.github.io/quant-finance/bond_price_and_yield.html) | [Edit code](https://koysor.github.io/quant-finance/bond_price_and_yield-edit.html) |
| Zero Curves and Credit Spreads | [View](https://koysor.github.io/quant-finance/curve_and_spreads.html) | [Edit code](https://koysor.github.io/quant-finance/curve_and_spreads-edit.html) |
| Distributions: Normal vs Lognormal | [View](https://koysor.github.io/quant-finance/distributions_normal_vs_lognormal.html) | [Edit code](https://koysor.github.io/quant-finance/distributions_normal_vs_lognormal-edit.html) |
| Itô's Lemma | [View](https://koysor.github.io/quant-finance/itos_lemma.html) | [Edit code](https://koysor.github.io/quant-finance/itos_lemma-edit.html) |
| Martingales | [View](https://koysor.github.io/quant-finance/martingales.html) | [Edit code](https://koysor.github.io/quant-finance/martingales-edit.html) |
| Real-World Pricing | [View](https://koysor.github.io/quant-finance/real_world_pricing.html) | [Edit code](https://koysor.github.io/quant-finance/real_world_pricing-edit.html) |
| Risk-Neutral Pricing | [View](https://koysor.github.io/quant-finance/risk_neutral_pricing.html) | [Edit code](https://koysor.github.io/quant-finance/risk_neutral_pricing-edit.html) |
| Simulate Geometric Brownian Motion Paths | [View](https://koysor.github.io/quant-finance/simulate_geometric_brownian_motion_paths.html) | [Edit code](https://koysor.github.io/quant-finance/simulate_geometric_brownian_motion_paths-edit.html) |
| Trinomial Walk | [View](https://koysor.github.io/quant-finance/trinomial_walk.html) | [Edit code](https://koysor.github.io/quant-finance/trinomial_walk-edit.html) |

Notebooks in `local/` require live market data or the `quant_finance` library and are not published to GitHub Pages. Run them locally with `uv run marimo edit <path>`:

| Notebook | Local command |
|----------|---------------|
| S&P 500 data ingestion | `uv run marimo edit notebooks/local/sp500_data_ingestion.py` |
| Data ingestion examples | `uv run marimo edit notebooks/local/data_ingestion_examples.py` |
| SPX implied volatility smiles (needs the option history) | `uv run marimo edit notebooks/local/volatility_smile.py` |
| Yahoo Finance index prices | `uv run marimo edit notebooks/local/yfinance_index_prices.py` |
