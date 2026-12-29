"""LaTeX showing the shared Black-Scholes steps with numbers substituted in.

The app pages use these lines to show their working. Rates and volatility are
written as decimals, as the formulae use them.
"""

import math

from quant_finance.pricing.black_scholes import black_scholes_d1_d2


def d1_latex(
    S: float, K: float, T: float, r: float, sigma: float, q: float = 0.0
) -> str:
    """Write out d1 = (ln(S / K) + (r - q + sigma^2 / 2) * T) / (sigma * sqrt(T)).

    Args:
        S: Current stock price, above zero
        K: Strike price, above zero
        T: Time to expiry in years, above zero
        r: Continuously compounded risk-free rate
        sigma: Annualised volatility, above zero
        q: Continuous dividend yield

    Returns:
        A LaTeX equation ending in the value of d1 to 4 decimal places

    Raises:
        ValueError: If S, K, T or sigma is not above zero, as there is then no
            working to show
    """
    if min(S, K, T, sigma) <= 0:
        raise ValueError("S, K, T and sigma must be above zero")
    d1, _ = black_scholes_d1_d2(S, K, T, r, sigma, q)
    return (
        rf"d_1 = \frac{{\ln({S:.2f} / {K:.2f}) + ({r:.4f} - {q:.4f} "
        rf"+ \frac{{1}}{{2}} \times {sigma:.2f}^2) \times {T:.2f}}}"
        rf"{{{sigma:.2f} \sqrt{{{T:.2f}}}}} = {d1:.4f}"
    )


def d2_latex(
    S: float, K: float, T: float, r: float, sigma: float, q: float = 0.0
) -> str:
    """Write out d2 = d1 - sigma * sqrt(T).

    Takes the same arguments as d1_latex.

    Returns:
        A LaTeX equation ending in the value of d2 to 4 decimal places

    Raises:
        ValueError: If S, K, T or sigma is not above zero
    """
    if min(S, K, T, sigma) <= 0:
        raise ValueError("S, K, T and sigma must be above zero")
    d1, d2 = black_scholes_d1_d2(S, K, T, r, sigma, q)
    return rf"d_2 = {d1:.4f} - {sigma:.2f} \sqrt{{{T:.2f}}} = {d2:.4f}"


def density_latex(d1: float) -> str:
    """Write out the standard normal density N'(d1) = exp(-d1^2 / 2) / sqrt(2 pi).

    Args:
        d1: The point at which to evaluate the density

    Returns:
        A LaTeX equation ending in the density to 4 decimal places
    """
    density = math.exp(-(d1**2) / 2) / math.sqrt(2 * math.pi)
    return rf"N'(d_1) = \frac{{1}}{{\sqrt{{2\pi}}}} e^{{-({d1:.4f})^2 / 2}} = {density:.4f}"
