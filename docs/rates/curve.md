# Zero curves

`quant_finance.rates.curve` builds discount curves and reads zero, forward and par rates off them. `quant_finance.rates.gilt` supplies the UK gilt curve from the Bank of England.

## Discount factors and rates

The discount factor \(D(t)\) is the value today of 1 paid after \(t\) years. The zero rate compounded \(f\) times a year, and the continuously compounded rate, are

\[
z(t) = f\left(D(t)^{-1/(ft)} - 1\right), \qquad z_c(t) = -\frac{\ln D(t)}{t}.
\]

The forward rate from \(t_1\) to \(t_2\) is the zero rate implied by \(D(t_1)/D(t_2)\). The par yield is the coupon at which a new bond prices at 100:

\[
y_{\text{par}}(T) = f\,\frac{1 - D(T)}{\sum_{k=1}^{fT} D(k/f)}.
\]

Between coupon dates the par yield is interpolated in a straight line.

## Interpolation

\(\ln D(t)\) is interpolated in a straight line between the curve's maturities, so the forward rate is constant in each interval and jumps between them. This is simple, stable and keeps discount factors positive, but the steps in forward rates would not suit pricing forward-starting trades. Before the first maturity the zero rate is flat. There is no extrapolation beyond the last.

## Bootstrapping US Treasury par yields

`bootstrap_par_curve` solves for one discount factor at a time, shortest first, so that each par bond prices at 100:

\[
1 = \frac{y_{\text{par}}(T)}{f}\sum_{k=1}^{fT} D(k/f) + D(T).
\]

Coupons that fall after the previous maturity are discounted on the interpolated curve, which depends on the unknown \(D(T)\), so each step is solved numerically. Maturities of one coupon period or less are single payments, and their yields are simple interest rates, as the US Treasury quotes bills:

\[
D(T) = \frac{1}{1 + y_{\text{par}}(T)\,T}.
\]

The inputs are FRED's constant-maturity yields, which the US Treasury interpolates from traded securities.[^h15] The result is therefore an approximation to the curve, not one fitted to bond prices.

## UK gilt curve

The Bank of England fits a zero curve to gilt prices each day,[^as] and publishes continuously compounded rates monthly to five years and half-yearly to 40.[^boe] No bootstrapping is needed. The shortest maturity published varies from day to day: on 17 December 2026 it was eight months.

The Bank quotes its par yields on a continuous basis. `par_yield` compounds at the coupon frequency, to compare with a bond's yield, so its figures are a few basis points higher. Converted to the same basis, they agree to within 3 basis points at 5, 10 and 20 years, and the zero rates match the Bank's database exactly.

## Limits

A curve dated one day is used with settlement on the next business day, and time is measured from settlement. There is no swap or SONIA curve, and no fitted form such as Nelson-Siegel.

## References

[^h15]: Board of Governors of the Federal Reserve System. *Selected Interest Rates (Daily) – H.15*. Series available from FRED, Federal Reserve Bank of St. Louis.
[^as]: Anderson, N. and Sleath, J. (2001). *New estimates of the UK real and nominal yield curves*. Bank of England Working Paper No. 126.
[^boe]: Bank of England. *Yield curves*, [bankofengland.co.uk/statistics/yield-curves](https://www.bankofengland.co.uk/statistics/yield-curves).

## API

::: quant_finance.rates.curve

::: quant_finance.rates.gilt
