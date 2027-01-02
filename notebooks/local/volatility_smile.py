import marimo

__generated_with = "0.25.1"
app = marimo.App(width="full")


@app.cell
def _():
    from pathlib import Path

    import marimo as mo
    import matplotlib.pyplot as plt
    import pandas as pd

    from quant_finance.volatility.chain import volatility_smiles

    return Path, mo, pd, plt, volatility_smiles


@app.cell
def _(mo):
    mo.md("""
    # SPX implied volatility smiles

    The **implied volatility** of an option is the volatility at which the
    Black-Scholes formula gives its market price. Plotted against strike for one
    expiry date, it forms the **smile**. The horizontal axis is
    **log-moneyness** \\(y = \\ln(K / F_T)\\), where \\(K\\) is the strike and
    \\(F_T\\) the forward price for that expiry: 0 is at the money, negative
    values are lower strikes. The shaded band runs from the volatility of the
    bid (best buying price) to that of the ask (best selling price).

    This notebook runs locally only: it reads option history made by
    `quant_finance.data_ingestion.optionsdx`.
    """)
    return


@app.cell
def _(Path, mo):
    history_folder = Path.home() / "data/quant-finance/options_history/symbol=SPX"
    date_input = mo.ui.text(value="2023-03-15", label="Quote date (YYYY-MM-DD)")
    date_input
    return date_input, history_folder


@app.cell
def _(date_input, history_folder, mo, pd, volatility_smiles):
    day_files = sorted((history_folder / f"date={date_input.value}").glob("*.parquet"))
    mo.stop(not day_files, mo.md(f"No quotes for {date_input.value}."))
    smiles = volatility_smiles(pd.read_parquet(day_files[0]))
    return (smiles,)


@app.cell
def _(mo, smiles):
    expiry_input = mo.ui.dropdown(
        options=smiles["Expiration"].unique().tolist(),
        value=smiles["Expiration"].iloc[0],
        label="Expiry date",
    )
    expiry_input
    return (expiry_input,)


@app.cell
def _(expiry_input, mo, plt, smiles):
    smile = smiles[smiles["Expiration"] == expiry_input.value]
    figure, axes = plt.subplots(figsize=(10, 5))
    axes.fill_between(
        smile["LogMoneyness"],
        smile["BidVolatility"] * 100,
        smile["AskVolatility"] * 100,
        alpha=0.25,
        label="bid to ask",
    )
    axes.plot(
        smile["LogMoneyness"],
        smile["ImpliedVolatility"] * 100,
        ".",
        markersize=3,
        label="mid",
    )
    axes.set_xlabel("log-moneyness ln(K / F)")
    axes.set_ylabel("implied volatility (%)")
    axes.grid(alpha=0.3)
    axes.legend()
    mo.vstack(
        [
            mo.md(
                f"Forward **{smile['Forward'].iloc[0]:,.2f}**, discount factor "
                f"**{smile['Discount'].iloc[0]:.4f}**"
            ),
            figure,
        ]
    )
    return


@app.cell
def _(smiles):
    smiles
    return


if __name__ == "__main__":
    app.run()
