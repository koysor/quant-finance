"""The Streamlit wrappers around the data fetchers."""

import pandas as pd

from quant_finance.data_ingestion import streamlit_helpers


def test_cached_function_keeps_its_name_and_result():
    @streamlit_helpers.st_cache_data_ingestion(ttl=60, show_spinner=False)
    def double(value: int) -> int:
        return 2 * value

    assert double.__name__ == "double"
    assert double(21) == 42


def test_market_data_summary():
    prices = pd.DataFrame(
        {
            "Close": [100.0, 110.0],
            "High": [101.0, 112.0],
            "Low": [99.0, 108.0],
            "Volume": [10.0, 30.0],
        }
    )

    summary = streamlit_helpers.format_market_data_summary(prices)

    assert summary["change"] == 10.0
    assert summary["period_return"] == 10.0
    assert summary["avg_volume"] == 20.0
