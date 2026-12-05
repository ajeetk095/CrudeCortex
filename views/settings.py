"""Settings & Status — preferences, integration health, cache controls."""
from __future__ import annotations

import platform

import pandas as pd
import streamlit as st

from crudecortex.config import VERSION, api_keys, mail_settings
from crudecortex.live.market import INSTRUMENTS
from ui.components import filter_panel, page_header, section, show_table
from ui.data import clear_live_caches, get_snapshot
from ui.live import REFRESH_CHOICES, refresh_seconds

page_header("Settings & Status", "Preferences for this session and a health-check of every integration.",
            section="Resources", icon="⚙️")

with filter_panel("Preferences (this session)", "🎛️"):
    labels = list(REFRESH_CHOICES)
    cur = next((k for k, v in REFRESH_CHOICES.items() if v == refresh_seconds()), "30 s")
    choice = st.selectbox("Live-data auto-refresh", labels, index=labels.index(cur),
                          help="How often live strips and dashboards re-poll the market feed.")
    st.session_state["refresh_s"] = REFRESH_CHOICES[choice]
    if st.button("🧹 Clear caches & reload live data"):
        st.cache_data.clear()
        clear_live_caches()
        st.success("Caches cleared.")

section("Integration status")
mail, keys, snap = mail_settings(), api_keys(), get_snapshot()
n_ok = sum(q.ok for q in snap.quotes.values())
rows = [
    {"Integration": "Market data (Yahoo Finance)", "Status": "✅ reachable" if n_ok else "❌ unreachable",
     "Detail": f"{n_ok}/{len(INSTRUMENTS)} instruments · {snap.retrieved_at}"},
    {"Integration": "Gmail contact form", "Status": "✅ configured" if mail.configured else "⚠️ not configured",
     "Detail": f"sender {mail.user}" if mail.configured else "set GMAIL_USER and GMAIL_APP_PASSWORD"},
    {"Integration": "FRED API key (optional)", "Status": "✅ present" if keys["FRED_API_KEY"] else "— not set",
     "Detail": "only needed by scripts/collect_data.py"},
    {"Integration": "EIA API key (optional)", "Status": "✅ present" if keys["EIA_API_KEY"] else "— not set",
     "Detail": "only needed by scripts/collect_data.py"},
]
show_table(pd.DataFrame(rows), hide_index=True)
st.caption("Secrets are never displayed — only whether they are present.")

section("About this build")
st.markdown(f"- Version **{VERSION}**  \n- Python {platform.python_version()}  \n- Streamlit {st.__version__}")
