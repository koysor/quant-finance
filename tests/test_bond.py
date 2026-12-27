"""Bond pricing against published figures, and its edge cases.

Two official sources check the calculations independently:

- US Treasury auction results (``data/treasury_auctions.csv``), which publish
  the yield, price and accrued interest of each auction;
- UK Debt Management Office syndication results, which publish the price and
  gross redemption yield of each new gilt.
"""

import importlib.util
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

from quant_finance.pricing.bond import (
    FixedRateBond,
    accrued_interest,
    bond_risk,
    business_days_before,
    cash_flows,
    clean_price,
    dirty_price,
    england_bank_holidays,
    next_business_day,
    price_in_32nds,
    yield_from_price,
)

AUCTIONS = pd.read_csv(
    Path(__file__).parent / "data" / "treasury_auctions.csv",
    comment="#",
    parse_dates=["issue_date", "maturity_date"],
)


def _auction_bond(row):
    return FixedRateBond.treasury(
        row.coupon_pct / 100, row.maturity_date.date(), convention="treasury"
    )


class TestTreasuryAuctions:
    def test_the_data_is_there(self):
        assert len(AUCTIONS) > 1_300

    def test_every_auction_price(self):
        errors = {
            (row.cusip, row.auction_date): float(
                clean_price(
                    _auction_bond(row), row.issue_date.date(), row.yield_pct / 100
                )
            )
            - row.price_per100
            for row in AUCTIONS.itertuples()
        }
        # Published to six decimal places
        assert {k: v for k, v in errors.items() if abs(v) > 1.01e-6} == {}

    def test_every_published_accrued_interest(self):
        published = AUCTIONS.dropna(subset=["accrued_per1000"])
        assert len(published) > 600
        for row in published.itertuples():
            accrued = accrued_interest(_auction_bond(row), row.issue_date.date())
            assert accrued * 10 == pytest.approx(row.accrued_per1000, abs=6e-6)


# (coupon, maturity, settlement, first coupon if long, price, yield in percent)
DMO_SYNDICATIONS = [
    pytest.param(
        0.045,
        date(2035, 3, 7),
        date(2025, 2, 12),
        date(2025, 9, 7),
        99.706,
        4.5363,
        id="4.5% 2035, long first coupon",
    ),
    pytest.param(
        0.05375,
        date(2056, 1, 31),
        date(2025, 5, 21),
        None,
        99.566,
        5.4047,
        id="5.375% 2056, short first coupon",
    ),
    pytest.param(
        0.0475,
        date(2035, 10, 22),
        date(2025, 9, 3),
        date(2026, 4, 22),
        98.972,
        4.8786,
        id="4.75% 2035, long first coupon",
    ),
    pytest.param(
        0.0525,
        date(2041, 1, 31),
        date(2025, 10, 15),
        None,
        101.621,
        5.0969,
        id="5.25% 2041, short first coupon",
    ),
]


@pytest.mark.parametrize(
    "coupon, maturity, settlement, first_coupon, price, published", DMO_SYNDICATIONS
)
def test_dmo_syndication(coupon, maturity, settlement, first_coupon, price, published):
    bond = FixedRateBond.gilt(
        coupon, maturity, issue_date=settlement, first_coupon=first_coupon
    )
    # Price to 3 decimal places and yield to 4 allow 0.0001 percentage points
    assert yield_from_price(bond, settlement, price) * 100 == pytest.approx(
        published, abs=1e-4
    )


class TestWorkedExample:
    """A 4% two-year bond on a coupon date at 5%, summed by hand."""

    BOND = FixedRateBond(0.04, date(2028, 3, 7))
    SETTLEMENT = date(2026, 3, 7)

    def test_price(self):
        expected = sum(2 / 1.025**i for i in range(1, 5)) + 100 / 1.025**4
        assert dirty_price(self.BOND, self.SETTLEMENT, 0.05) == pytest.approx(expected)
        assert expected == pytest.approx(98.119, abs=5e-4)

    def test_cash_flows(self):
        assert cash_flows(self.BOND, self.SETTLEMENT) == [
            (date(2026, 9, 7), 2.0),
            (date(2027, 3, 7), 2.0),
            (date(2027, 9, 7), 2.0),
            (date(2028, 3, 7), 102.0),
        ]

    def test_no_accrued_interest_on_a_coupon_date(self):
        assert accrued_interest(self.BOND, self.SETTLEMENT) == 0.0


class TestConventions:
    MATURITY = date(2031, 3, 7)
    SETTLEMENT = date(2026, 6, 6)

    def prices(self, settlement):
        return {
            convention: float(
                dirty_price(
                    FixedRateBond(0.05, self.MATURITY, convention=convention),
                    settlement,
                    0.05,
                )
            )
            for convention in ("gilt", "street", "treasury")
        }

    def test_part_period(self):
        prices = self.prices(self.SETTLEMENT)
        assert prices["street"] == prices["gilt"]
        assert prices["treasury"] < prices["gilt"]

    def test_final_period(self):
        settlement = date(2030, 12, 7)
        stub = 90 / 181
        prices = self.prices(settlement)
        assert prices["gilt"] == pytest.approx(102.5 / 1.025**stub)
        assert prices["street"] == pytest.approx(102.5 / (1 + stub * 0.025))
        assert prices["treasury"] == pytest.approx(prices["street"])


# The worked comparison in docs/pricing/bond.md: (settlement, then clean,
# accrued and dirty for a gilt, a US market trade and a US auction)
UK_US_COMPARISON = [
    (
        date(2026, 9, 7),
        (92.0503, 1.0055, 93.0558),
        (92.0503, 1.0055, 93.0558),
        (92.0432, 1.0055, 93.0487),
    ),
    (
        date(2026, 11, 30),
        (92.1949, -0.0765, 92.1184),
        (92.1930, 1.9235, 94.1165),
        (92.1919, 1.9235, 94.1154),
    ),
    (
        date(2036, 9, 8),
        (99.7524, 1.0164, 100.7688),
        (99.7447, 1.0164, 100.7611),
        (99.7447, 1.0164, 100.7611),
    ),
]


@pytest.mark.parametrize("settlement, gilt, market, auction", UK_US_COMPARISON)
def test_documented_uk_us_comparison(settlement, gilt, market, auction):
    maturity = date(2036, 12, 7)
    bonds = [
        FixedRateBond.gilt(0.04, maturity),
        FixedRateBond.treasury(0.04, maturity),
        FixedRateBond.treasury(0.04, maturity, convention="treasury"),
    ]
    for bond, expected in zip(bonds, [gilt, market, auction]):
        risk = bond_risk(bond, settlement, 0.05)
        actual = (risk.clean_price, risk.accrued_interest, risk.dirty_price)
        assert actual == pytest.approx(expected, abs=5e-5)


@pytest.mark.parametrize(
    "price, quoted",
    [
        (99.5, "99-16"),
        (92.050294, "92-01+"),
        (100.0, "100-00"),
        (99.999, "100-00"),
    ],
)
def test_price_in_32nds(price, quoted):
    assert price_in_32nds(price) == quoted


@pytest.mark.parametrize("price", [-1.0, float("nan")])
def test_price_in_32nds_rejects_nonsense(price):
    with pytest.raises(ValueError):
        price_in_32nds(price)


class TestExDividend:
    BOND = FixedRateBond.gilt(0.04, date(2036, 12, 7))
    # Seven business days before Monday 7 December 2026
    EX_DATE = date(2026, 11, 26)

    def test_ex_dividend_date(self):
        assert business_days_before(date(2026, 12, 7), 7) == self.EX_DATE

    def test_coupon_goes_to_the_buyer_on_the_ex_date(self):
        assert cash_flows(self.BOND, self.EX_DATE)[0] == (date(2026, 12, 7), 2.0)
        assert accrued_interest(self.BOND, self.EX_DATE) > 0

    def test_coupon_stays_with_the_seller_afterwards(self):
        settlement = date(2026, 11, 27)
        assert cash_flows(self.BOND, settlement)[0] == (date(2026, 12, 7), 0.0)
        assert accrued_interest(self.BOND, settlement) == pytest.approx(-2 * 10 / 183)

    def test_clean_price_barely_moves_as_the_bond_goes_ex(self):
        before = clean_price(self.BOND, self.EX_DATE, 0.04)
        after = clean_price(self.BOND, date(2026, 11, 27), 0.04)
        assert after == pytest.approx(before, abs=0.01)

    def test_holidays_move_the_ex_date(self):
        # The August bank holiday falls in the run-up to 7 September 2026
        assert business_days_before(date(2026, 9, 7), 7) == date(2026, 8, 26)
        assert business_days_before(date(2026, 9, 7), 7, holidays=[]) == date(
            2026, 8, 27
        )

    def test_final_coupon_can_be_ex_dividend(self):
        flows = cash_flows(self.BOND, date(2036, 12, 1))
        assert flows == [(date(2036, 12, 7), 100.0)]


class TestBankHolidays:
    def test_2026(self):
        assert sorted(england_bank_holidays(2026)) == [
            date(2026, 1, 1),
            date(2026, 4, 3),
            date(2026, 4, 6),
            date(2026, 5, 4),
            date(2026, 5, 25),
            date(2026, 8, 31),
            date(2026, 12, 25),
            date(2026, 12, 28),
        ]

    def test_substitute_days(self):
        assert date(2022, 1, 3) in england_bank_holidays(2022)
        assert {date(2022, 12, 26), date(2022, 12, 27)} <= england_bank_holidays(2022)
        assert {date(2027, 12, 27), date(2027, 12, 28)} <= england_bank_holidays(2027)

    def test_one_off_changes(self):
        assert date(2022, 9, 19) in england_bank_holidays(2022)
        assert date(2022, 5, 30) not in england_bank_holidays(2022)

    @pytest.mark.parametrize(
        "added, removed",
        [
            (date(1995, 5, 8), date(1995, 5, 1)),
            (date(1999, 12, 31), None),
            (date(2002, 6, 4), date(2002, 5, 27)),
            (date(2011, 4, 29), None),
            (date(2012, 6, 5), date(2012, 5, 28)),
        ],
    )
    def test_earlier_one_off_changes(self, added, removed):
        assert added in england_bank_holidays(added.year)
        assert removed not in england_bank_holidays(added.year)

    def test_jubilee_moves_the_ex_date(self):
        assert business_days_before(date(2012, 6, 7), 7) == date(2012, 5, 25)

    def test_next_business_day(self):
        assert next_business_day(date(2026, 12, 24)) == date(2026, 12, 29)
        assert next_business_day(date(2026, 12, 24), holidays=[]) == date(2026, 12, 25)


class TestCouponDates:
    def test_month_end_maturity_pays_at_month_ends(self):
        bond = FixedRateBond(0.04, date(2029, 2, 28))
        dates = [d for d, _ in cash_flows(bond, date(2027, 1, 15))]
        assert dates == [
            date(2027, 2, 28),
            date(2027, 8, 31),
            date(2028, 2, 29),
            date(2028, 8, 31),
            date(2029, 2, 28),
        ]

    def test_day_is_kept_after_a_shorter_month(self):
        bond = FixedRateBond(0.04, date(2028, 8, 30))
        dates = [d for d, _ in cash_flows(bond, date(2027, 1, 15))]
        assert dates[:3] == [date(2027, 2, 28), date(2027, 8, 30), date(2028, 2, 29)]


class TestFirstCoupons:
    MATURITY = date(2035, 3, 7)
    ISSUE = date(2025, 2, 12)

    def test_short(self):
        bond = FixedRateBond.gilt(0.045, self.MATURITY, issue_date=self.ISSUE)
        first_date, amount = cash_flows(bond, self.ISSUE)[0]
        assert first_date == date(2025, 3, 7)
        assert amount == pytest.approx(2.25 * 23 / 181)

    def test_long(self):
        bond = FixedRateBond.gilt(
            0.045, self.MATURITY, self.ISSUE, first_coupon=date(2025, 9, 7)
        )
        flows = cash_flows(bond, self.ISSUE)
        assert flows[0] == (date(2025, 3, 7), 0.0)
        assert flows[1][1] == pytest.approx(2.25 * (23 / 181 + 1))
        # Accrual carries on through the quasi-coupon date
        assert accrued_interest(bond, date(2025, 3, 7)) == pytest.approx(
            2.25 * 23 / 181
        )

    def test_regular_after_the_first_coupon(self):
        new = FixedRateBond.gilt(0.045, self.MATURITY, issue_date=self.ISSUE)
        seasoned = FixedRateBond.gilt(0.045, self.MATURITY)
        assert dirty_price(new, date(2026, 1, 5), 0.05) == dirty_price(
            seasoned, date(2026, 1, 5), 0.05
        )


class TestEdgeCases:
    BOND = FixedRateBond(0.04, date(2036, 12, 7))
    SETTLEMENT = date(2026, 12, 29)

    def test_zero_coupon(self):
        bond = FixedRateBond(0.0, date(2036, 12, 7))
        price = dirty_price(bond, date(2026, 12, 7), 0.05)
        assert price == pytest.approx(100 / 1.025**20)

    def test_negative_yield(self):
        price = float(clean_price(self.BOND, self.SETTLEMENT, -0.01))
        assert price > 140
        assert yield_from_price(self.BOND, self.SETTLEMENT, price) == pytest.approx(
            -0.01
        )

    def test_impossible_price_has_no_yield(self):
        assert pd.isna(yield_from_price(self.BOND, self.SETTLEMENT, -5.0))

    def test_an_array_of_yields(self):
        prices = dirty_price(self.BOND, self.SETTLEMENT, [0.03, 0.04, 0.05])
        assert prices.shape == (3,)
        assert prices[0] > prices[1] > prices[2]

    @pytest.mark.parametrize("settlement", [date(2036, 12, 7), date(2037, 1, 1)])
    def test_settlement_on_or_after_maturity(self, settlement):
        with pytest.raises(ValueError, match="maturity"):
            bond_risk(self.BOND, settlement, 0.04)

    def test_settlement_before_issue(self):
        bond = FixedRateBond(0.04, date(2036, 12, 7), issue_date=date(2026, 12, 1))
        with pytest.raises(ValueError, match="issue"):
            accrued_interest(bond, date(2026, 11, 1))

    def test_yield_too_negative(self):
        with pytest.raises(ValueError, match="negative"):
            dirty_price(self.BOND, self.SETTLEMENT, -2.5)

    @pytest.mark.parametrize(
        "kwargs",
        [
            {"coupon": -0.01},
            {"frequency": 3},
            {"convention": "isda"},
            {"ex_dividend_days": -1},
            {"issue_date": date(2040, 1, 1)},
            {"first_coupon": date(2027, 6, 7)},
            {"issue_date": date(2026, 1, 1), "first_coupon": date(2027, 1, 1)},
        ],
    )
    def test_nonsense_is_rejected(self, kwargs):
        with pytest.raises(ValueError):
            FixedRateBond(**{"coupon": 0.04, "maturity": date(2036, 12, 7)} | kwargs)


@pytest.fixture(scope="module")
def notebook():
    path = Path(__file__).parent.parent / "notebooks" / "bond_price_and_yield.py"
    spec = importlib.util.spec_from_file_location("bond_notebook", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    # The functions live in cells, so their code shows in the published view
    _, definitions = module.app.run()
    return SimpleNamespace(**definitions)


class TestNotebookAgreesWithLibrary:
    """The published notebook cannot import quant_finance, so it has its own
    short formulae. They must give the library's answers on regular periods.
    """

    # A settlement date part way through a coupon period
    SETTLEMENT = date(2026, 6, 6)
    MATURITY = date(2036, 3, 7)
    PERIODS = 20
    STUB = (date(2026, 9, 7) - date(2026, 6, 6)).days / 184

    @pytest.mark.parametrize(
        "simple, convention", [(False, "gilt"), (True, "treasury")]
    )
    def test_price_and_accrued(self, notebook, simple, convention):
        bond = FixedRateBond(0.04, self.MATURITY, convention=convention)
        assert notebook.dirty_price(
            0.04, 0.05, self.PERIODS, self.STUB, simple
        ) == pytest.approx(float(dirty_price(bond, self.SETTLEMENT, 0.05)))
        assert notebook.accrued_interest(0.04, self.STUB) == pytest.approx(
            accrued_interest(bond, self.SETTLEMENT)
        )

    def test_yield_and_risk(self, notebook):
        bond = FixedRateBond(0.04, self.MATURITY, convention="gilt")
        assert notebook.yield_from_price(
            0.04, 92.0, self.PERIODS, self.STUB
        ) == pytest.approx(yield_from_price(bond, self.SETTLEMENT, 92.0))
        expected = bond_risk(bond, self.SETTLEMENT, 0.05)
        assert notebook.risk(0.04, 0.05, self.PERIODS, self.STUB) == pytest.approx(
            (
                expected.macaulay_duration,
                expected.modified_duration,
                expected.dv01,
                expected.convexity,
            )
        )
