"""Reports & Downloads — datasets, model outputs and project documents."""
from __future__ import annotations

import os

import streamlit as st

from crudecortex.research.analytics import PROJECT_ROOT, data_dictionary_df
from ui.components import empty_state, filter_panel, page_header, section
from ui.data import get_research

page_header("Reports & Downloads", "Everything you can take away: data, model outputs and documents.",
            section="Resources", icon="📑")
rd = get_research()

DOC_DIR = os.path.realpath(os.path.join(PROJECT_ROOT, "documents"))
DOCS = {  # whitelist: label -> file name inside documents/
    "Official GWP1 assignment": "MScFE_660_Risk_Management_Group_Work_Project_1.pdf",
    "Group report (GWP1)": "MScFE 660_GWP1_14660_Report.pdf",
    "Alvi (2018) dissertation": "Alvi_2018_PGM_Crude_Oil.pdf",
}

items = [
    ("Data", "Sterilized dataset (CSV)", "sterilized_data.csv", rd.sterilized.to_csv().encode(), "text/csv"),
    ("Data", "Raw master dataset (CSV, unmodified)", "raw_data.csv", rd.raw.to_csv().encode(), "text/csv"),
    ("Data", "Cleaning log (CSV)", "cleaning_log.csv", rd.outlier_log.to_csv(index=False).encode(), "text/csv"),
    ("Data", "Data dictionary (CSV)", "data_dictionary.csv", data_dictionary_df().to_csv(index=False).encode(), "text/csv"),
]
html = st.session_state.get("last_report_html")
if html:
    items.append(("Model output", "Latest simulation report (HTML)", "crudecortex_simulation_report.html",
                  html.encode("utf-8"), "text/html"))
sim = st.session_state.get("sim")
if sim:
    items.append(("Model output", "Latest simulation price fan (CSV)", "simulation_fan.csv",
                  sim["fan"].to_csv(index_label="step").encode(), "text/csv"))
for label, fn in DOCS.items():
    path = os.path.realpath(os.path.join(DOC_DIR, fn))
    if path.startswith(DOC_DIR + os.sep) and os.path.isfile(path):      # no path traversal
        with open(path, "rb") as f:
            items.append(("Document", label + " (PDF)", fn, f.read(), "application/pdf"))

with filter_panel("Find a file"):
    c1, c2 = st.columns([2, 3])
    cat = c1.multiselect("Category", ["Data", "Model output", "Document"], default=["Data", "Model output", "Document"])
    q = c2.text_input("Search", placeholder="e.g. cleaning, report, simulation")

section("Files")
shown = [i for i in items if i[0] in cat and q.lower() in i[1].lower()]
if not shown:
    empty_state("No files match your filters.", "🔎")
for n, (c, label, fn, data, mime) in enumerate(shown):
    a, b, d = st.columns([1.2, 4, 1.4], vertical_alignment="center")
    a.markdown(f"**{c}**")
    b.markdown(f"{label}  \n<small>{fn} · {len(data) / 1024:,.0f} KB</small>", unsafe_allow_html=True)
    d.download_button("⬇️ Download", data, fn, mime, key=f"dl_{n}")
if not sim:
    st.info("Run a simulation to add model outputs to this list.")
    st.page_link("views/simulation.py", label="Go to Simulation →")
