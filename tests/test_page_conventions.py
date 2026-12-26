"""Every Streamlit page follows the conventions that need no judgement.

The page-auditor agent (.claude/agents/page-auditor.md) covers the rest.
"""

import ast
import io
import re
import tokenize
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
PAGES = sorted(ROOT.glob("app_*/pages/*.py"))
ICONS = {
    "app_quant_finance": "📊",
    "app_options": "📈",
    "app_fixed_income": "🏦",
    "app_portfolio_management": "💼",
}
AMERICAN = re.compile(
    r"\b(?:optimiz\w*|realiz\w*|analyz\w*|behavior\w*|colors?|modeling|"
    r"visualiz\w*|initializ\w*|normaliz\w*|minimiz\w*|maximiz\w*|centers?|"
    r"centered|caliber|meters?|favor|honor|utiliz\w*)\b",
    re.IGNORECASE,
)
PROSE_TOKENS = (tokenize.STRING, tokenize.FSTRING_MIDDLE, tokenize.COMMENT)


def method_calls(page):
    """Every ``something.name(...)`` call in the page."""
    tree = ast.parse(page.read_text(encoding="utf-8"))
    return [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
    ]


def page_id(page):
    return page.relative_to(ROOT).as_posix()


@pytest.mark.parametrize("page", PAGES, ids=page_id)
def test_page_config(page):
    configs = [c for c in method_calls(page) if c.func.attr == "set_page_config"]
    assert len(configs) == 1
    keywords = {
        k.arg: k.value.value
        for k in configs[0].keywords
        if isinstance(k.value, ast.Constant)
    }
    assert keywords.get("layout") == "wide"
    assert keywords.get("page_icon") == ICONS[page.parts[-3]]


@pytest.mark.parametrize("page", PAGES, ids=page_id)
def test_header_and_explanation(page):
    names = {call.func.attr for call in method_calls(page)}
    assert "header" in names, "no st.header()"
    assert names & {"write", "markdown"}, "no explanatory text"


@pytest.mark.parametrize("page", PAGES, ids=page_id)
def test_british_english(page):
    source = io.StringIO(page.read_text(encoding="utf-8"))
    found = [
        (token.start[0], match)
        for token in tokenize.generate_tokens(source.readline)
        # A string without a space is a keyword value such as "center", and a
        # script is JavaScript, whose API spells "behavior": neither is prose
        if token.type in PROSE_TOKENS
        and " " in token.string
        and "<script>" not in token.string
        for match in AMERICAN.findall(token.string)
    ]
    assert not found, f"American spellings (line, word): {found}"
