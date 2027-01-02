# Implied volatility smiles

`quant_finance.volatility.chain` turns one day's quotes on a European index option into an implied volatility smile for each expiry.

## Forward and discount factor

Put-call parity holds for European options whatever the model:

\[
C(K) - P(K) = D_T \, (F_T - K),
\]

where \(C\) and \(P\) are call and put prices at strike \(K\), \(F_T\) is the forward price to expiry \(T\) and \(D_T\) the discount factor to it. So a straight line through \(C - P\) against \(K\) has slope \(-D_T\) and crosses zero at \(F_T\). Neither an index level, an interest rate nor a dividend forecast is needed.

The line is fitted to mid prices of strikes within 5% of the money with the Theil-Sen estimator (the median of the slopes between all pairs of points), so that a few bad quotes do not move it. An expiry needs at least five such strikes.

## Volatilities

Each strike uses its out-of-the-money option: the put if \(K < F_T\), otherwise the call. Its price divided by \(D_T\) is Black's formula on the forward, which `implied_volatility` solves with the forward as the spot and a zero rate. The bid, mid and ask prices each give a volatility. Strikes are reported with their log-moneyness \(k = \ln(K / F_T)\).

## Assumptions and limitations

- Options are European. SPX qualifies; SPY, which is American, does not.
- Expiry is at 16:00 New York and a year is 365 days. AM-settled SPX contracts stop trading earlier, which matters in their last days.
- Only zero bids and crossed quotes are removed. Stale quotes are not detected.
- The discount factor of an expiry a few days away is poorly determined, since it is so close to 1. This barely affects the volatility.

::: quant_finance.volatility.chain
