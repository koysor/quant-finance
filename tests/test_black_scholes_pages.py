"""The Black-Scholes calculator and the Theta and Rho pages."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

PAGES = Path(__file__).parent.parent / "app_quant_finance" / "pages"


def open_page(name):
    return AppTest.from_file(str(PAGES / name), default_timeout=120).run()


def metrics(app):
    return [metric.value for metric in app.metric]


def test_calculator_prices_the_textbook_case():
    app = open_page("black_scholes.py")
    assert metrics(app) == ["£10.45", "£5.57"]


def formulae(app):
    return " ".join(element.value for element in app.latex)


def test_calculator_substitutes_the_values_into_the_formulae():
    app = open_page("black_scholes.py")
    text = formulae(app)
    for result in ("= 0.3500", "= 0.1500", r"\pounds 10.45", r"\pounds 5.57"):
        assert result in text
    assert "N(-0.1500)" in text

    app.number_input[0].set_value(120.0).run()
    text = formulae(app)
    assert r"\ln(100.00 / 120.00)" in text
    # d1 is now negative, so the put's N(-d1) must not show a double minus
    assert "N(--" not in text


@pytest.mark.parametrize(
    "page", [f"greeks_{name}.py" for name in ("delta", "gamma", "vega", "theta", "rho")]
)
def test_greek_working_ends_in_the_values_shown(page):
    app = open_page(page)
    # The radio is only on the pages that show a call or a put at a time
    for option_type in ("call", "put") if len(app.radio) else (None,):
        if option_type:
            app.radio[0].set_value(option_type).run()
        text = formulae(app)
        assert "d_1 = " in text
        for value in metrics(app):
            assert f"{value}" in text


def test_theta_working_subtracts_the_bracket_for_a_put():
    app = open_page("greeks_theta.py")
    assert r"& + \Big(" in formulae(app)
    app.radio[0].set_value("put").run()
    assert r"& - \Big(" in formulae(app)
    assert "N(-0.1500)" in formulae(app)


def test_theta_page_shows_both_units():
    app = open_page("greeks_theta.py")
    assert metrics(app) == ["-6.414", "-0.0176"]


def test_theta_is_positive_for_a_deep_in_the_money_put():
    app = open_page("greeks_theta.py")
    app.radio[0].set_value("put")
    app.number_input[1].set_value(50.0)
    app.run()
    assert float(app.metric[0].value) > 0


def test_rho_page_is_positive_for_calls_and_negative_for_puts():
    app = open_page("greeks_rho.py")
    assert metrics(app) == ["53.232", "0.5323"]
    app.radio[0].set_value("put").run()
    assert float(app.metric[0].value) < 0
