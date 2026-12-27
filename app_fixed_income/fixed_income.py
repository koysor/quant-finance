import streamlit as st

st.set_page_config(page_title="Fixed Income Toolkit", page_icon="🏦", layout="wide")

st.sidebar.title("🏦 Fixed Income")

st.header("Fixed Income Toolkit")

st.write(
    "Interactive pages on bonds and fixed income markets. Choose a page from the "
    "sidebar:"
)

st.markdown(
    "- **Bond Calculator:** price a UK gilt or US Treasury bond from its yield, or "
    "the reverse, with accrued interest, DV01, duration and convexity.\n"
    "- **Curves and Spreads:** the gilt and Treasury zero curves, and a corporate "
    "bond's G-spread, Z-spread and spread DV01 against them.\n"
    "- **Treasury Yield Curve:** today's par yield curve from 1 month to 30 years, how "
    "it compares with earlier dates, what its shape says about expected interest "
    "rates, and the 10Y–2Y and 10Y–3M spreads over time."
)
