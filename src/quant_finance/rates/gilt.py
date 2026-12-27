"""The Bank of England's UK gilt zero curve.

The Bank estimates a nominal spot (zero-coupon) curve from gilt prices each
business day, by the method of Anderson and Sleath (2001), and publishes it in
two spreadsheet sheets: monthly maturities up to five years, and half-yearly
ones up to 40. The rates are continuously compounded and in percent. The
shortest maturity published changes from day to day, as gilts near redemption
drop out of the estimate.

Source: Bank of England. Publication is aimed at noon on the following
business day.
"""

import io
import urllib.request
import zipfile
from datetime import datetime

import pandas as pd

from quant_finance.rates.curve import ZeroCurve

BOE_LATEST_CURVES_URL = (
    "https://www.bankofengland.co.uk/-/media/boe/files/statistics/"
    "yield-curves/latest-yield-curve-data.zip"
)

_WORKBOOK_NAME = "GLC Nominal"
# Each sheet, the label of its row of maturities, and how many make a year
_SHEETS = (("4. spot curve", "years:", 1), ("3. spot, short end", "months:", 12))


def parse_boe_spot_workbook(content: bytes) -> pd.DataFrame:
    """Read the spot curve sheets of the Bank's nominal gilt workbook.

    Returns:
        Zero rates in percent, continuously compounded: one row for each date,
        one column for each maturity in years, shortest first. A maturity not
        published on a date is NaN

    Raises:
        ValueError: If the workbook does not have the expected layout
    """
    # Imported here so that the rest of the package loads without it
    from openpyxl import load_workbook

    workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    try:
        frames = []
        for sheet, label, per_year in _SHEETS:
            if sheet not in workbook.sheetnames:
                raise ValueError(f"the workbook has no {sheet!r} sheet")
            rows = list(workbook[sheet].iter_rows(values_only=True))
            frames.append(_parse_sheet(rows, label, per_year))
    finally:
        workbook.close()

    half_yearly, monthly = frames
    # The sheets overlap up to five years, where they hold the same curve
    frame = half_yearly.combine_first(monthly).dropna(how="all")
    if frame.empty:
        raise ValueError("the workbook holds no curves")
    return frame.sort_index().sort_index(axis=1)


def _parse_sheet(
    rows: list[tuple[object, ...]], label: str, per_year: int
) -> pd.DataFrame:
    """Rates by date and maturity in years, from one sheet's rows."""
    header = next((row for row in rows if row and row[0] == label), None)
    if header is None:
        raise ValueError(f"a sheet has no {label!r} row")
    # Rounded to whole months, so that the two sheets' maturities line up
    maturities = [
        round(float(str(v)) * 12 / per_year) / 12 for v in header[1:] if v is not None
    ]
    dated = [row for row in rows if row and isinstance(row[0], datetime)]
    frame = pd.DataFrame(
        [row[1 : len(maturities) + 1] for row in dated],
        index=pd.DatetimeIndex([row[0] for row in dated], name="Date"),
        columns=maturities,
    )
    # Holidays appear as rows with no rates, sometimes holding error text
    return frame.apply(pd.to_numeric, errors="coerce")


def parse_boe_curve_zip(content: bytes) -> pd.DataFrame:
    """Read the nominal gilt spot curves from the Bank's download.

    Raises:
        ValueError: If there is no nominal gilt workbook in the archive
        zipfile.BadZipFile: If the download is not a ZIP archive
    """
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        name = next((n for n in archive.namelist() if _WORKBOOK_NAME in n), None)
        if name is None:
            raise ValueError(f"the download has no {_WORKBOOK_NAME} workbook")
        return parse_boe_spot_workbook(archive.read(name))


def fetch_gilt_spot_curves(timeout: float = 30.0) -> pd.DataFrame:
    """Download this month's daily gilt spot curves from the Bank of England.

    Errors are not caught: a network failure raises ``urllib.error.URLError``.

    Returns:
        As for parse_boe_spot_workbook
    """
    request = urllib.request.Request(
        BOE_LATEST_CURVES_URL, headers={"User-Agent": "quant-finance/1.0"}
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
        content = response.read()
    return parse_boe_curve_zip(content)


def gilt_zero_curve(spot_rates: pd.Series) -> ZeroCurve:
    """A curve from one day's row of the Bank's spot rates, in percent."""
    rates = spot_rates.dropna()
    return ZeroCurve.from_zero_rates(
        [float(t) for t in rates.index], [float(r) / 100 for r in rates]
    )
