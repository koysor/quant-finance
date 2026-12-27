# Credit spreads

`quant_finance.pricing.spread` measures a fixed-rate bond's price against a government [zero curve](../rates/curve.md). The extra yield over government bonds pays for the chance of default and for being harder to sell.

## Measures

| Measure | Definition |
|---|---|
| G-spread | \(G = y - y_{\text{gov}}\): the bond's yield less the government par yield at its maturity |
| Z-spread | The constant \(s\) added to every zero rate that reproduces the dirty price |
| Spread DV01 | \(\frac{1}{2}\left[P(s - 0.0001) - P(s + 0.0001)\right]\): the fall in price for a 1 bp wider spread |

The Z-spread solves

\[
P = \sum_i \frac{C_i}{\left(1 + \dfrac{z(t_i) + s}{f}\right)^{f t_i}}
\]

where \(C_i\) is the payment at time \(t_i\), \(P\) the dirty price and \(f\) the coupons a year. Zero rates and the spread are compounded at the coupon frequency, the usual market basis. Cash flows, accrued interest and ex-dividend rules come from [the bond module](bond.md), and time is counted in coupon periods on the same basis, so on a flat curve the price matches the yield formula.

## Reading the numbers

- On a flat curve the G-spread and Z-spread are equal. They separate as the curve steepens, and more for bonds with high coupons, because the Z-spread weights each payment date.
- A spread depends on the curve chosen. Two systems can quote different spreads for the same price and both be correct.
- A negative spread means the bond is priced richer than government bonds. For a corporate bond that usually points to a bad price or bad static data.

## Exceptions

`ValueError` is raised when the bond matures before the curve starts or after it ends, when no spread gives the price, and, for the G-spread, when less than one coupon period remains.

## Validation

- A two-payment case worked by hand.
- On a flat curve, the price agrees with the yield formula for any coupon, maturity and yield.
- QuantLib, used only in the tests: bootstrapped discount factors and Z-spreads agree.[^quantlib]

## Not covered

Asset swap spreads, option-adjusted spreads for callable bonds, default probabilities and recovery rates.

## References

[^quantlib]: QuantLib, a free library for quantitative finance, [quantlib.org](https://www.quantlib.org/).

## API

::: quant_finance.pricing.spread
