---
name: new-page
description: Generate a new Streamlit page following project conventions
disable-model-invocation: true
argument-hint: [app-name] [page-name]
---

Create a new Streamlit page following the quantitative finance project conventions.

**App:** $0 (one of: quant_finance, options, fixed_income, portfolio_management)
**Page name:** $1 (snake_case filename without .py extension)

Follow "Code Standards" in `AGENTS.md`. In addition, the page has:

1. **Page config** — `st.set_page_config(page_title="...", page_icon="...", layout="wide")` with the correct icon:
   - `app_quant_finance/` — `📊`
   - `app_options/` — `📈`
   - `app_fixed_income/` — `🏦`
   - `app_portfolio_management/` — `💼`
2. **Header** — `st.header("Page Title")`
3. **Educational content** — introductory `st.write()` explaining the concept
4. **Calculations** — imported from `quant_finance` (add to `src/quant_finance/` with tests in `tests/` if missing)
5. **Mathematical formulation** — LaTeX via `st.latex()` with corresponding `st.code(latex_code, language="latex")`
6. **Interactive example** — sliders or inputs with a matplotlib visualisation
7. **Citation** — `st.caption()` with author and year
8. **Terms** — `st.expander("Terms used on this page")` near the top, explaining every term and symbol the page introduces that is not explained where it first appears

Create the file at: `app_$0/pages/$1.py`

Then run `uv run ruff format .`, `uv run ruff check .` and `uv run pytest tests/test_page_conventions.py tests/test_pages.py`, and fix any failures.
