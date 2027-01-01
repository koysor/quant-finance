"""The Black-Scholes page and the five Greek pages that follow it."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = Path(__file__).parent.parent / "app_quant_finance" / "quantitative_finance.py"
PAGES = APP.parent / "pages"


def open_page(name):
    return AppTest.from_file(str(PAGES / name), default_timeout=120).run()


def metrics(app):
    return [metric.value for metric in app.metric]


def test_calculator_prices_the_textbook_case():
    app = open_page("01_black_scholes.py")
    assert metrics(app) == ["£10.45", "£5.57"]


def formulae(app):
    return " ".join(element.value for element in app.latex)


def test_calculator_substitutes_the_values_into_the_formulae():
    app = open_page("01_black_scholes.py")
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
    "page", sorted(path.name for path in PAGES.glob("*_greeks_*.py"))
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
    app = open_page("04_greeks_theta.py")
    assert r"& + \Big(" in formulae(app)
    app.radio[0].set_value("put").run()
    assert r"& - \Big(" in formulae(app)
    assert "N(-0.1500)" in formulae(app)


def test_theta_page_shows_both_units():
    app = open_page("04_greeks_theta.py")
    assert metrics(app) == ["-6.414", "-0.0176"]


def test_theta_is_positive_for_a_deep_in_the_money_put():
    app = open_page("04_greeks_theta.py")
    app.radio[0].set_value("put")
    app.number_input[1].set_value(50.0)
    app.run()
    assert float(app.metric[0].value) > 0


def test_rho_page_is_positive_for_calls_and_negative_for_puts():
    app = open_page("06_greeks_rho.py")
    assert metrics(app) == ["53.232", "0.5323"]
    app.radio[0].set_value("put").run()
    assert float(app.metric[0].value) < 0


def open_app():
    """The whole app, as a reader uses it, with its navigation and links."""
    return AppTest.from_file(str(APP), default_timeout=120).run()


def links(app):
    return [element.proto.label for element in app.get("page_link")]


@pytest.mark.parametrize(
    "page, expected",
    [
        ("01_black_scholes", ["Next: Delta →"]),
        ("02_greeks_delta", ["← Previous: Black-Scholes", "Next: Gamma →"]),
        ("03_greeks_gamma", ["← Previous: Delta", "Next: Theta →"]),
        ("04_greeks_theta", ["← Previous: Gamma", "Next: Vega →"]),
        ("05_greeks_vega", ["← Previous: Theta", "Next: Rho →"]),
        ("06_greeks_rho", ["← Previous: Vega"]),
    ],
)
def test_pages_link_in_reading_order(page, expected):
    app = open_app().switch_page(f"pages/{page}.py").run()
    assert not app.exception
    assert links(app) == expected


def test_the_option_is_carried_from_page_to_page():
    app = open_app().switch_page("pages/01_black_scholes.py").run()
    app.number_input[1].set_value(120.0)
    app.slider[1].set_value(35)
    app.run()

    app.switch_page("pages/04_greeks_theta.py").run()
    assert app.number_input[1].value == 120.0
    assert app.slider[1].value == 35
    app.radio[0].set_value("put").run()

    app.switch_page("pages/02_greeks_delta.py").run()
    app.switch_page("pages/06_greeks_rho.py").run()
    assert app.number_input[1].value == 120.0
    assert app.radio[0].value == "put"


def test_pde_terms_sum_to_zero_with_a_dividend():
    app = open_page("01_black_scholes.py")
    app.slider[3].set_value(6.0).run()
    sums = [line for line in formulae(app).split(r"\text{") if r"\quad" in line]
    assert len(sums) == 2
    assert all(line.split("= ")[-1].startswith("0.000") for line in sums)
