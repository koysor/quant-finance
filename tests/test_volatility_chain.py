"""Tests for the volatility smiles, using quotes generated from known inputs."""

import numpy as np
import pandas as pd
import pytest

from quant_finance.pricing.black_scholes import black_scholes_price
from quant_finance.volatility.chain import (
    clean_quotes,
    implied_forward,
    volatility_smiles,
    years_to_expiry,
)

FORWARD = 4000.0
DISCOUNT = 0.98
VOLATILITY = 0.2
QUOTED = pd.Timestamp("2023-03-15 20:00", tz="UTC")  # 16:00 in New York
EXPIRY = "2023-09-15"
SPREAD = 0.1


def make_chain(expiry: str = EXPIRY) -> pd.DataFrame:
    """Calls and puts priced by Black's formula, quoted either side of it."""
    strikes = np.arange(3500.0, 4501.0, 25.0)
    years = years_to_expiry(pd.Series([expiry]), pd.Series([QUOTED])).iloc[0]
    sides = []
    for option_type in ("call", "put"):
        prices = DISCOUNT * black_scholes_price(
            FORWARD,
            strikes,
            years,
            0.0,
            VOLATILITY,
            option_type=option_type,
        )
        sides.append(
            pd.DataFrame(
                {
                    "Expiration": expiry,
                    "Strike": strikes,
                    "OptionType": option_type,
                    "Bid": prices - SPREAD,
                    "Ask": prices + SPREAD,
                    "SnapshotTime": QUOTED,
                }
            )
        )
    return pd.concat(sides, ignore_index=True)


def test_clean_quotes_drops_zero_bids_and_crossed_quotes() -> None:
    quotes = pd.DataFrame({"Bid": [1.0, 0.0, 3.0], "Ask": [2.0, 1.0, 2.0]})

    assert clean_quotes(quotes)["Mid"].tolist() == [1.5]


def test_years_run_to_the_new_york_close() -> None:
    years = years_to_expiry(pd.Series(["2023-03-16"]), pd.Series([QUOTED]))

    assert years.iloc[0] == pytest.approx(1 / 365)


def test_forward_and_discount_are_recovered_despite_bad_quotes() -> None:
    chain = clean_quotes(make_chain())
    at_the_money_calls = (chain["OptionType"] == "call") & chain["Strike"].isin(
        [3975.0, 4050.0]
    )
    chain.loc[at_the_money_calls, "Mid"] += 40.0

    estimate = implied_forward(chain)

    assert estimate.forward == pytest.approx(FORWARD, abs=0.01)
    assert estimate.discount == pytest.approx(DISCOUNT, abs=1e-6)


def test_forward_needs_both_calls_and_puts() -> None:
    chain = clean_quotes(make_chain())

    with pytest.raises(ValueError, match="only calls"):
        implied_forward(chain[chain["OptionType"] == "call"])


def test_forward_needs_enough_pairs() -> None:
    chain = clean_quotes(make_chain())

    with pytest.raises(ValueError, match="Only 4 strikes"):
        implied_forward(chain[chain["Strike"] <= 3575])


def test_unbelievable_discount_is_rejected() -> None:
    chain = clean_quotes(make_chain())
    # Swapping calls and puts turns the slope upside down
    chain["OptionType"] = chain["OptionType"].map({"call": "put", "put": "call"})

    with pytest.raises(ValueError, match="discount"):
        implied_forward(chain)


def test_smile_recovers_the_volatility_from_out_of_the_money_options() -> None:
    smiles = volatility_smiles(make_chain())

    assert len(smiles) == 41
    assert smiles["ImpliedVolatility"].to_numpy() == pytest.approx(VOLATILITY, abs=1e-6)
    assert (smiles["BidVolatility"] < smiles["AskVolatility"]).all()
    puts = smiles["OptionType"] == "put"
    assert (smiles.loc[puts, "LogMoneyness"] < 0).all()
    assert (smiles.loc[~puts, "LogMoneyness"] > -1e-9).all()


def test_closed_and_thin_expiries_are_left_out() -> None:
    thin = make_chain("2023-10-20").head(3)
    quotes = pd.concat([make_chain(), make_chain("2023-03-14"), thin])

    assert volatility_smiles(quotes)["Expiration"].unique().tolist() == [EXPIRY]


def test_bad_input_raises() -> None:
    next_day = make_chain().assign(SnapshotTime=QUOTED + pd.Timedelta(days=1))

    with pytest.raises(ValueError, match="more than one day"):
        volatility_smiles(pd.concat([make_chain(), next_day]))
    with pytest.raises(ValueError, match="Missing columns: Bid"):
        volatility_smiles(make_chain().drop(columns="Bid"))
    with pytest.raises(ValueError, match="No expiry"):
        volatility_smiles(make_chain("2023-03-14"))
