"""The Black-Scholes calculator and the Theta and Rho pages."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

PAGES = Path(__file__).parent.parent / "app_quant_finance" / "pages"


def open_page(name):
    return AppTest.from_file(str(PAGES / name), default_timeout=120).run()


def metrics(app):
    return [metric.value for metric in app.metric]


def test_calculator_prices_the_textbook_case():
    app = open_page("black_scholes.py")
    assert metrics(app) == ["£10.45", "£5.57"]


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
