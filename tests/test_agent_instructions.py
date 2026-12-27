"""AI instructions live in AGENTS.md alone, so the copies cannot drift apart."""

from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent


@pytest.mark.parametrize("name", ["CLAUDE.md", "GEMINI.md"])
def test_file_only_imports_agents_md(name):
    text = (ROOT / name).read_text(encoding="utf-8")
    assert text.strip() == "@AGENTS.md", f"put the guidance in AGENTS.md, not {name}"


def test_copilot_file_only_points_to_agents_md():
    text = (ROOT / ".github" / "copilot-instructions.md").read_text(encoding="utf-8")
    assert "(../AGENTS.md)" in text
    assert len(text.strip().splitlines()) == 1, "put the guidance in AGENTS.md"
