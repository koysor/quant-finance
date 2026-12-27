"""Interest rates: zero curves, and UK gilt and US Treasury yield data."""

from quant_finance.rates.curve import ZeroCurve, bootstrap_par_curve
from quant_finance.rates.gilt import fetch_gilt_spot_curves, gilt_zero_curve
from quant_finance.rates.treasury import (
    TENOR_YEARS,
    TREASURY_SERIES,
    curve_on,
    fetch_treasury_par_yields,
    yield_spread,
)

__all__ = [
    "TENOR_YEARS",
    "TREASURY_SERIES",
    "ZeroCurve",
    "bootstrap_par_curve",
    "curve_on",
    "fetch_gilt_spot_curves",
    "fetch_treasury_par_yields",
    "gilt_zero_curve",
    "yield_spread",
]
