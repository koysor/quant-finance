# Payoffs and strategies

`quant_finance.options.payoffs` gives the profit or loss at expiry of single options and of multi-leg strategies, net of the premium paid or received.

## Single options

For a terminal stock price \(S_T\), strike \(K\) and premium \(c\) (call) or \(p\) (put):

| Position | Profit at expiry | Break-even \(S_T\) |
|---|---|---|
| Long call | \(\max(S_T - K, 0) - c\) | \(K + c\) |
| Short call | \(c - \max(S_T - K, 0)\) | \(K + c\) |
| Long put | \(\max(K - S_T, 0) - p\) | \(K - p\) |
| Short put | \(p - \max(K - S_T, 0)\) | \(K - p\) |

The premium is not discounted: these are profits measured at expiry, as on a payoff diagram, and they ignore the interest that could be earned on the premium.

## Strategies

A strategy is a list of `OptionLeg`s, each an option type, a strike and a signed quantity (positive long, negative short), plus the net premium paid for the whole position:

\[
\text{profit}(S_T) = \sum_{i} q_i \max\!\left(\phi_i (S_T - K_i), 0\right) - \text{net premium}.
\]

Common examples, with \(K_1 < K_2 < K_3\):

| Strategy | Legs |
|---|---|
| Bull call spread | \(+1\) call \(K_1\), \(-1\) call \(K_2\) |
| Straddle | \(+1\) call \(K\), \(+1\) put \(K\) |
| Strangle | \(+1\) put \(K_1\), \(+1\) call \(K_2\) |
| Butterfly | \(+1\) call \(K_1\), \(-2\) calls \(K_2\), \(+1\) call \(K_3\), with \(K_2 = (K_1 + K_3)/2\) |

## Risk limits

For options that share one expiry, the payoff is a straight line between strikes. `strategy_risk` therefore finds the maximum profit and loss by evaluating it at zero and at each strike, and treats them as unlimited when the slope above the highest strike is not zero in that direction. A butterfly's maximum loss equals its net debit only when its strikes are equally spaced, and a condor's only when \(K_2 - K_1 = K_4 - K_3\).

## Strategies across expiries

A call time butterfly is long one near-term call, short two mid-term calls and long one far-term call, all with strike \(K\). At mid-term expiry the near-term call has already paid \(\max(S_1 - K, 0)\), where \(S_1\) was the stock price on its expiry date:

\[
\text{profit}(S_2) = \max(S_1 - K, 0) - 2\max(S_2 - K, 0) + C(S_2, K, \tau) - \text{net debit},
\]

where \(C\) is the Black-Scholes price of the far-term call with \(\tau\) years left. The position is then net short one call, so the loss has no upper limit.

A call diagonal spread is short a near-term call with strike \(K_n\) and long a far-term call with strike \(K_f\). Valued at near-term expiry, its maximum loss is

\[
\max\!\left(\text{net debit} + \max(K_f e^{-r\tau} - K_n, 0),\; 0\right).
\]

## API

::: quant_finance.options.payoffs
