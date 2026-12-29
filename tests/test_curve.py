"""Zero curves and the Bank of England's gilt data.

The data files in tests/data hold the curves of 17 December 2026 from the Bank
of England and from FRED.
"""

import io
import math
import zipfile
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from openpyxl import Workbook

from quant_finance.rates.curve import ZeroCurve, bootstrap_par_curve
from quant_finance.rates.gilt import (
    gilt_zero_curve,
    parse_boe_curve_zip,
    parse_boe_spot_workbook,
)
from quant_finance.rates.treasury import TENOR_YEARS

DATA = Path(__file__).parent / "data"


def boe_curve() -> ZeroCurve:
    frame = pd.read_csv(DATA / "boe_gilt_spot_curve.csv", comment="#")
    return gilt_zero_curve(frame.set_index("maturity")["rate"])


def treasury_par_yields() -> dict[float, float]:
    frame = pd.read_csv(DATA / "treasury_par_yields.csv", comment="#")
    return {TENOR_YEARS[t]: y / 100 for t, y in zip(frame["tenor"], frame["yield"])}


class TestBootstrap:
    def test_worked_by_hand(self):
        curve = bootstrap_par_curve({0.5: 0.04, 1.0: 0.05})
        first = 1 / 1.02
        second = (1 - 0.025 * first) / 1.025
        assert curve.discount_factors == pytest.approx((first, second))

    def test_reprices_the_treasury_curve(self):
        par = treasury_par_yields()
        curve = bootstrap_par_curve(par)
        for maturity, rate in par.items():
            if maturity > 0.5:
                assert curve.par_yield(maturity) == pytest.approx(rate, abs=1e-12)
            else:
                assert curve.discount_factor(maturity) == pytest.approx(
                    1 / (1 + rate * maturity)
                )

    def test_short_yields_are_simple_interest(self):
        curve = bootstrap_par_curve({1 / 12: 0.05, 0.25: 0.05})
        assert curve.discount_factors == pytest.approx(
            (1 / (1 + 0.05 / 12), 1 / (1 + 0.05 / 4))
        )

    def test_flat_par_curve_is_a_flat_zero_curve(self):
        curve = bootstrap_par_curve({t: 0.05 for t in (0.5, 1, 2, 5, 30)})
        assert curve.zero_rate([0.25, 0.5, 4.0, 30.0]) == pytest.approx(0.05)

    @pytest.mark.parametrize(
        ("par", "message"),
        [
            ({}, "at least one"),
            ({0.5: 0.04, 1.2: 0.05}, "whole coupon period"),
            ({1.0: 0.01, 10.0: 5.0}, "no discount factor"),
        ],
    )
    def test_rejects_what_it_cannot_solve(self, par, message):
        with pytest.raises(ValueError, match=message):
            bootstrap_par_curve(par)


class TestZeroCurve:
    curve = ZeroCurve.from_zero_rates([1.0, 2.0], [0.04, 0.05])

    def test_interpolates_log_discount_factors(self):
        assert float(self.curve.discount_factor(1.5)) == pytest.approx(
            math.exp(-(0.04 + 0.10) / 2)
        )

    def test_is_flat_before_the_first_maturity(self):
        assert float(self.curve.zero_rate(0.1, None)) == pytest.approx(0.04)
        assert float(self.curve.discount_factor(0.0)) == 1.0

    def test_forward_rate(self):
        assert self.curve.forward_rate(1.0, 2.0, None) == pytest.approx(0.06)

    def test_par_yield_between_coupon_dates(self):
        ends = [self.curve.par_yield(t) for t in (1.0, 1.5)]
        assert self.curve.par_yield(1.25) == pytest.approx(sum(ends) / 2)

    @pytest.mark.parametrize(
        ("times", "factors"),
        [((), ()), ((1.0,), ()), ((0.0,), (1.0,)), ((2.0, 1.0), (0.9, 0.8))]
        + [((1.0,), (-0.5,)), ((1.0,), (float("nan"),))],
    )
    def test_rejects_an_invalid_curve(self, times, factors):
        with pytest.raises(ValueError):
            ZeroCurve(times, factors)

    def test_does_not_extrapolate(self):
        with pytest.raises(ValueError, match="covers"):
            self.curve.discount_factor(2.1)
        with pytest.raises(ValueError, match="covers"):
            self.curve.discount_factor(-0.1)
        with pytest.raises(ValueError, match="positive time"):
            self.curve.zero_rate(0.0)
        with pytest.raises(ValueError, match="coupon period"):
            self.curve.par_yield(0.4)
        with pytest.raises(ValueError, match="after start"):
            self.curve.forward_rate(2.0, 1.0)


class TestBankOfEnglandData:
    # The Bank's own figures for 17 December 2026, from its statistics database
    ZERO = {5: 4.6506, 10: 5.0402, 20: 5.6088}
    PAR = {5: 4.6351, 10: 5.0, 20: 5.3978}

    def test_zero_rates_match_the_published_database(self):
        curve = boe_curve()
        for maturity, rate in self.ZERO.items():
            assert float(curve.zero_rate(maturity, None)) * 100 == pytest.approx(
                rate, abs=5e-5
            )

    def test_par_yields_are_close_to_the_published_ones(self):
        # The Bank quotes par yields on a continuous basis, and its curve is a
        # spline where this one is piecewise, so agreement is to a few bp
        curve = boe_curve()
        for maturity, rate in self.PAR.items():
            continuous = 2 * math.log1p(curve.par_yield(maturity) / 2)
            assert continuous * 100 == pytest.approx(rate, abs=0.03)


def workbook(rows=None, short=None, sheet="4. spot curve") -> bytes:
    """A workbook laid out like the Bank's, with its two spot curve sheets."""
    book = Workbook()
    page = book.active
    page.title = sheet
    for row in ROWS if rows is None else rows:
        page.append(row)
    page = book.create_sheet("3. spot, short end")
    for row in SHORT_ROWS if short is None else short:
        page.append(row)
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


ROWS = [
    [None, "UK nominal spot curve"],
    ["Maturity"],
    ["years:", 0.5, 1, 1.5],
    ["#VALUE!"],
    [datetime(2026, 12, 2), 4.1, 4.2, 4.3],
    [datetime(2026, 12, 1), None, 4.0, 4.2],
    [datetime(2026, 12, 3)],
    [None],
]

SHORT_ROWS = [
    ["months:", 5, 6],
    ["years:", 0.41666664999999997, 0.49999997999999996],
    [datetime(2026, 12, 1), 3.9, None],
    [datetime(2026, 12, 2), 4.0, 4.1],
]


class TestWorkbookParsing:
    def test_merges_the_two_sheets_in_order(self):
        frame = parse_boe_spot_workbook(workbook())
        assert list(frame.columns) == [5 / 12, 0.5, 1.0, 1.5]
        assert list(frame.index) == list(pd.to_datetime(["2026-12-01", "2026-12-02"]))
        assert np.isnan(frame.iloc[0][0.5])

    def test_missing_maturities_are_left_out_of_the_curve(self):
        frame = parse_boe_spot_workbook(workbook())
        assert gilt_zero_curve(frame.iloc[0]).times == (5 / 12, 1.0, 1.5)

    def test_finds_the_nominal_workbook_in_the_download(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("GLC Real daily data.xlsx", b"not this one")
            archive.writestr("GLC Nominal daily data.xlsx", workbook(ROWS))
        assert len(parse_boe_curve_zip(buffer.getvalue())) == 2

    @pytest.mark.parametrize(
        ("content", "message"),
        [
            (workbook(sheet="other"), "no '4. spot curve' sheet"),
            (workbook([["nothing"]]), "no 'years:' row"),
            (workbook(short=[["nothing"]]), "no 'months:' row"),
            (workbook(ROWS[:4], SHORT_ROWS[:2]), "no curves"),
        ],
    )
    def test_rejects_an_unexpected_layout(self, content, message):
        with pytest.raises(ValueError, match=message):
            parse_boe_spot_workbook(content)

    def test_rejects_a_download_without_the_workbook(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("OIS daily data.xlsx", b"")
        with pytest.raises(ValueError, match="no GLC Nominal"):
            parse_boe_curve_zip(buffer.getvalue())
