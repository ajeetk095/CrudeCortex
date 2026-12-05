"""CrudeCortex — The brain behind the barrel.

Crude-oil research, live simulation and risk analytics.
Run:  streamlit run app.py
"""
from pathlib import Path

import streamlit as st

from crudecortex.config import APP_NAME, APP_TAGLINE
from ui.components import inject_css
from ui.layout import render_footer, render_header
from ui.navigation import build_navigation

st.set_page_config(
    page_title=f"{APP_NAME} — {APP_TAGLINE}",
    page_icon="🛢️",
    layout="wide",
    initial_sidebar_state="expanded",
    menu_items={"Get help": "https://github.com/ajeetk095",
                "About": f"{APP_NAME} — crude-oil research, live simulation & risk analytics."},
)
ASSETS = Path(__file__).parent / "assets"
try:
    st.logo(str(ASSETS / "logo.svg"), icon_image=str(ASSETS / "icon.svg"), size="large")
except Exception:          # older Streamlit without st.logo
    pass
inject_css()

sections, page_objs = build_navigation()
page = st.navigation(sections)          # sidebar = navigation only

render_header(page_objs)
page.run()
render_footer()
