"""Smoke tests: every Streamlit page runs without raising.

Each page is run headless with Streamlit's AppTest, and each button on it is
clicked, so code that only runs after a click (simulations, plots) is
covered too. This catches import errors, typos and library API changes in
pages, which the unit tests do not exercise.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from quant_finance.rates import gilt, treasury

ROOT = Path(__file__).parent.parent
PAGES = sorted(ROOT.glob("app_*/pages/*.py")) + sorted(ROOT.glob("app_*/*.py"))


def fake_fred_series(series_ids, start, end, timeout=30.0):
    """Synthetic upward-sloping yields on business days, in place of FRED."""
    index = pd.bdate_range(start, end, name="Date")
    return pd.DataFrame(
        {
            series: 3.0 + 0.1 * i + np.zeros(len(index))
            for i, series in enumerate(series_ids)
        },
        index=index,
    )


@pytest.fixture(autouse=True)
def offline_fred(monkeypatch):
    """Pages that download Treasury yields get synthetic data, not FRED's."""
    monkeypatch.setattr(treasury, "fetch_fred_series", fake_fred_series)


def fake_gilt_spot_curves(timeout=30.0):
    """A synthetic gilt curve, in place of the Bank of England's."""
    maturities = np.arange(0.5, 40.5, 0.5)
    index = pd.DatetimeIndex(["2026-12-17"], name="Date")
    return pd.DataFrame([4.0 + 0.02 * maturities], index=index, columns=maturities)


@pytest.fixture(autouse=True)
def offline_gilts(monkeypatch):
    """Pages that download the gilt curve get synthetic data."""
    monkeypatch.setattr(gilt, "fetch_gilt_spot_curves", fake_gilt_spot_curves)


def test_pages_were_found():
    """Guards the test below against passing because the glob found nothing."""
    assert len(PAGES) >= 4


@pytest.mark.parametrize("page", PAGES, ids=lambda p: str(p.relative_to(ROOT)))
def test_page_runs(page, monkeypatch):
    # Entry scripts load images by paths relative to the repository root
    monkeypatch.chdir(ROOT)
    app = AppTest.from_file(str(page), default_timeout=120).run()
    assert not app.exception, [e.value for e in app.exception]

    for index in range(len(app.button)):
        app.button[index].click().run()
        assert not app.exception, [e.value for e in app.exception]


class TestCurveAndSpreadsPage:
    """The paths the smoke test cannot reach with the default inputs."""

    @pytest.fixture
    def app(self, monkeypatch):
        monkeypatch.chdir(ROOT)
        page = ROOT / "app_fixed_income" / "pages" / "curve_and_spreads.py"
        return AppTest.from_file(str(page), default_timeout=120).run()

    @pytest.mark.parametrize("market", ["UK gilt", "US Treasury"])
    def test_shows_spreads_on_each_curve(self, app, market):
        app.radio(key="market").set_value(market).run()
        assert not app.exception
        assert not app.error
        assert [m.label for m in app.metric][1:3] == ["G-spread", "Z-spread"]

    def test_warns_of_a_negative_spread(self, app):
        app.number_input(key="price").set_value(130.0).run()
        assert "negative" in app.warning[0].value

    def test_explains_a_bond_the_curve_cannot_price(self, app):
        maturity = app.date_input(key="maturity")
        maturity.set_value(maturity.value.replace(year=2075)).run()
        assert "beyond the curve" in app.error[0].value
        assert not app.exception


def open_page(monkeypatch, app_dir, name):
    monkeypatch.chdir(ROOT)
    page = ROOT / app_dir / "pages" / name
    return AppTest.from_file(str(page), default_timeout=120).run()


def test_impossible_correlations_show_an_error(monkeypatch):
    app = open_page(
        monkeypatch, "app_portfolio_management", "portfolio_variance_matrix.py"
    )
    for slider in app.slider:
        if slider.label.startswith("Correlation"):
            slider.set_value(-0.9)
    app.run()
    assert not app.exception
    assert "cannot all hold" in app.error[0].value


@pytest.mark.parametrize(
    "strategy",
    ["Butterfly", "Condor", "Christmas Tree", "Time Butterfly", "Diagonal Spreads"],
)
def test_volatility_spread_runs(monkeypatch, strategy):
    """The smoke test only reaches the strategy selected by default."""
    app = open_page(monkeypatch, "app_options", "volatility_spreads.py")
    app.selectbox[0].select(strategy).run()
    assert not app.exception, [e.value for e in app.exception]
    assert any("Max" in m.value or "Best case" in m.value for m in app.markdown)
