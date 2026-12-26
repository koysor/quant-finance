# Fixed-rate bonds

`quant_finance.pricing.bond` prices conventional UK gilts and US Treasury notes and bonds, finds the yield from a price, and measures the risk.

## Assumptions

- A fixed coupon, paid \(f\) times a year, and 100 repaid at maturity. Prices are per 100 nominal.
- Coupon dates are counted back from maturity and are not moved for weekends. A bond maturing at a month end pays at month ends.
- Accrual is actual/actual (ICMA): actual days over the actual days in the coupon period.
- The yield \(y\) is a decimal, compounded \(f\) times a year. This differs from the rest of the library, where rates are continuously compounded.

## Price from yield

Let \(c\) be the annual coupon rate, \(w\) the days from settlement to the next coupon date over the days in that coupon period, and \(n\) the number of full periods from that date to maturity. With \(v = 1/(1 + y/f)\), the dirty price under compound discounting is[^dmo]

\[
P = v^{w} \left( \sum_{i=0}^{n} \frac{100c}{f}\, v^{i} + 100\, v^{n} \right).
\]

The **accrued interest** is the seller's share of the next coupon, \((1 - w)\,100c/f\) in a regular period, and the quoted **clean price** is \(P\) less accrued interest.

There is no formula for the yield in terms of the price except in the final period, so `yield_from_price` solves for it numerically.

## Conventions

| Convention | Part period | Final period | Used for |
|---|---|---|---|
| `gilt` | \(v^{w}\) | \(v^{w}\) | Gilts[^dmo] |
| `street` | \(v^{w}\) | \(1/(1 + wy/f)\) | Market quoting of US Treasuries |
| `treasury` | \(1/(1 + wy/f)\) | \(1/(1 + wy/f)\) | US Treasury auctions |

The same yield can therefore give different prices. Half way through a period at a 5% yield, a 5% semi-annual bond is worth about 0.008 per 100 less under `treasury` than under `gilt`, roughly 770 on 10 million nominal.

## Ex-dividend period

A gilt goes ex-dividend seven business days before a coupon date.[^dmo] A buyer settling **after** that date does not receive the coupon: it leaves the price, and accrued interest becomes \(-w\,100c/f\), which is negative. Business days exclude weekends and the bank holidays of England and Wales, which `england_bank_holidays` derives from the usual rules plus the one-off changes from 1995 to 2023. `holidays` replaces that whole calendar, so to add a holiday announced since, pass it together with the usual ones, for example `england_bank_holidays(year) | {new_date}`.

## First coupons

A new issue's first coupon period can be shorter or longer than usual. Give `issue_date`, and for a long first period also `first_coupon`. The first payment, and the interest accrued until then, are proportional to the number of coupon periods covered.

## Risk

The sensitivities are exact derivatives of the dirty price under the bond's convention.

| Measure | Definition | Meaning |
|---|---|---|
| Macaulay duration | \(D_{\text{mac}} = \sum_i t_i\, \text{PV}_i / P\) | Average time to the payments, in years |
| Modified duration | \(D_{\text{mod}} = -\frac{1}{P} \frac{dP}{dy}\) | Fraction of value lost per unit rise in yield |
| DV01 | \(-\frac{dP}{dy} \times 0.0001\) | Fall in price per 100 for a one basis point rise |
| Convexity | \(\mathcal{C} = \frac{1}{P} \frac{d^2P}{dy^2}\) | Curvature of price in yield |

Under compound discounting, \(D_{\text{mod}} = D_{\text{mac}} / (1 + y/f)\).

## Validation

- Every nominal US Treasury note and bond auction since 2008 with published results (1,399 auctions): the price matches to the six decimal places published.[^auctions]
- Four gilt syndications of 2025, with short and long first coupons: the yield implied by the published price matches the published yield to 0.0001 percentage points.[^syndications]

## Not covered

Bills, strips, index-linked and floating-rate bonds, callable bonds, and holiday calendars outside England and Wales. A single yield discounts every payment, so this module cannot say whether a bond is cheap against a yield curve.

## References

[^dmo]: United Kingdom Debt Management Office (2024). *Formulae for Calculating Gilt Prices from Yields*, 4th edition.
[^auctions]: US Department of the Treasury. *Treasury Securities Auctions Data*, fiscaldata.treasury.gov.
[^syndications]: United Kingdom Debt Management Office (2025). Syndicated gilt launch result notices for 4½% Treasury Gilt 2035, 5⅜% Treasury Gilt 2056, 4¾% Treasury Gilt 2035 and 5¼% Treasury Gilt 2041.

## API

::: quant_finance.pricing.bond
