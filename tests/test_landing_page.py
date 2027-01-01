"""The GitHub Pages landing page is written by hand, so check its links."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
PAGE = (ROOT / "landing" / "index.html").read_text(encoding="utf-8")
LINKS = set(re.findall(r'href="([^"]+)"', PAGE))
NOTEBOOKS = sorted(path.stem for path in (ROOT / "notebooks").glob("*.py"))


@pytest.mark.parametrize("name", NOTEBOOKS)
def test_every_notebook_is_linked(name):
    assert {f"{name}.html", f"{name}-edit.html"} <= LINKS


def test_every_notebook_link_exists():
    linked = {
        link.removesuffix(".html").removesuffix("-edit")
        for link in LINKS
        if link.endswith(".html") and "://" not in link
    }
    assert linked <= set(NOTEBOOKS)


def test_every_docs_link_exists():
    for link in LINKS:
        if link.startswith("docs/") and link != "docs/":
            page = link.removeprefix("docs/").rstrip("/")
            assert (ROOT / "docs" / f"{page}.md").is_file(), link


def test_every_app_page_link_exists():
    apps = {
        "quant": "app_quant_finance",
        "options": "app_options",
        "fixed-income": "app_fixed_income",
        "portfolio": "app_portfolio_management",
    }
    for app, page in re.findall(
        r'href="https://koysor\.duckdns\.org/([\w-]+)/(\w+)"', PAGE
    ):
        # Streamlit leaves a numeric ordering prefix out of the page's address
        files = (ROOT / apps[app] / "pages").glob("*.py")
        assert page in {re.sub(r"^\d+_", "", f.stem) for f in files}, f"{app}/{page}"
