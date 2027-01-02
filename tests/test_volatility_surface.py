"""Tests for the surface interpolation and publishing, using made-up data."""

from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quant_finance.volatility.publish import PUBLISHED_COLUMNS, main
from quant_finance.volatility.surface import (
    load_smiles,
    published_dates,
    published_folder,
    smile_volatility,
    volatility_grid,
)
from tests.test_volatility_chain import VOLATILITY, make_chain


def make_smile(days: float, volatility: float, edge: float = 0.2) -> pd.DataFrame:
    """A flat smile quoted from -edge to +edge."""
    return pd.DataFrame(
        {
            "Expiration": f"{days:05.0f}",
            "YearsToExpiry": days / 365,
            "LogMoneyness": [-edge, 0.0, edge],
            "ImpliedVolatility": volatility,
        }
    )


def test_smile_is_not_extrapolated() -> None:
    values = smile_volatility(make_smile(30, 0.2), [-0.3, -0.1, 0.2, 0.3])

    assert values[1:3] == pytest.approx([0.2, 0.2])
    assert np.isnan(values[[0, 3]]).all()


def test_time_interpolation_is_linear_in_total_variance() -> None:
    smiles = pd.concat([make_smile(100, 0.2), make_smile(300, 0.3)])

    grid = volatility_grid(smiles, [0.0], [100, 200, 300, 400])

    middle = np.sqrt((0.2**2 * 100 + 0.3**2 * 300) / 2 / 200)
    assert grid[:3, 0] == pytest.approx([0.2, middle, 0.3])
    assert np.isnan(grid[3, 0])


def test_grid_rejects_bad_input() -> None:
    with pytest.raises(ValueError, match="positive"):
        volatility_grid(make_smile(30, 0.2), [0.0], [0])
    with pytest.raises(ValueError, match="no smiles"):
        volatility_grid(make_smile(30, 0.2).head(0), [0.0], [30])
    with pytest.raises(ValueError, match="no implied"):
        smile_volatility(make_smile(30, np.nan), [0.0])


def test_folder_comes_from_the_environment(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("VOLATILITY_DATA_DIR", str(tmp_path))

    assert published_folder() == tmp_path
    assert published_dates(tmp_path / "missing") == []


def test_published_smiles_hold_no_prices_and_read_back(tmp_path: Path) -> None:
    day = tmp_path / "history" / "date=2023-03-15"
    day.mkdir(parents=True)
    make_chain().to_parquet(day / "1600.parquet")
    output = tmp_path / "published"
    options = ["--history", str(tmp_path / "history"), "--output", str(output)]

    assert main(["2023-03-15", *options]) == 0
    assert main(["2023-03-16", *options]) == 1

    assert published_dates(output) == [date(2023, 3, 15)]
    smiles = load_smiles(output, date(2023, 3, 15))
    assert list(smiles.columns) == PUBLISHED_COLUMNS
    assert not {"Bid", "Mid", "Ask"} & set(smiles.columns)
    assert smiles["ImpliedVolatility"].to_numpy() == pytest.approx(VOLATILITY, abs=1e-5)
