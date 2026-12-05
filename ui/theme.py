"""Design tokens + the single global stylesheet.

All colours meet WCAG 2.1 AA contrast (≥ 4.5:1 for text) against the surfaces
they are used on. Spacing follows an 8-px scale; radius and shadow are shared
tokens so every card, button and input looks like part of one system.
"""
from __future__ import annotations

# ---- colour tokens ------------------------------------------------------
PRIMARY = "#B84E12"        # buttons / links (white text 5.1:1)
PRIMARY_DARK = "#9A3F0C"   # headings accents / text on light (6.8:1)
ACCENT = "#E8842C"         # decorative fills only (use NAVY text on it, 5.6:1)
NAVY = "#1A2733"
BLUE = "#1F6FB2"
GREEN = "#2E7D32"
AMBER = "#B45309"
RED = "#C62828"
PURPLE = "#7B1FA2"
GRAY = "#5B6470"           # muted text (5.7:1 on the page background)
SURFACE = "#FFFFFF"
BG = "#FBF9F5"
BG_SOFT = "#F4F1EC"
BORDER = "#E6D8C5"
ORANGE = ACCENT            # backwards-compatible alias used by research pages

# ---- layout tokens ------------------------------------------------------
RADIUS = "12px"
SHADOW = "0 1px 3px rgba(26,39,51,.08), 0 4px 12px rgba(26,39,51,.05)"
CONTENT_MAX_WIDTH = "1240px"

CHART_COLORS = [ACCENT, BLUE, GREEN, PURPLE, RED, "#0F766E", AMBER]

CSS = f"""
<style>
:root {{
  --cc-primary:{PRIMARY}; --cc-primary-dark:{PRIMARY_DARK}; --cc-accent:{ACCENT};
  --cc-navy:{NAVY}; --cc-gray:{GRAY}; --cc-border:{BORDER}; --cc-radius:{RADIUS};
  --cc-shadow:{SHADOW}; --cc-bg:{BG}; --cc-surface:{SURFACE};
}}
/* ---------- page canvas & grid ---------- */
.stApp {{ background: linear-gradient(180deg,{BG} 0%,{BG_SOFT} 100%); color:{NAVY}; }}
[data-testid="stMainBlockContainer"], .block-container {{
  max-width:{CONTENT_MAX_WIDTH}; padding-top:4.5rem; padding-bottom:2rem;
  padding-left:clamp(1rem,3vw,2.5rem); padding-right:clamp(1rem,3vw,2.5rem); }}
h1,h2,h3,h4 {{ color:{NAVY}; letter-spacing:-.01em; }}
h1 {{ font-weight:800 !important; font-size:clamp(1.6rem,3.2vw,2.3rem) !important; }}
h2 {{ font-size:clamp(1.25rem,2.2vw,1.6rem) !important; margin-top:1.4rem !important; }}
a {{ color:{PRIMARY_DARK}; }}

/* ---------- accessibility: visible keyboard focus ---------- */
:focus-visible {{ outline:3px solid {BLUE} !important; outline-offset:2px !important; border-radius:6px; }}
@media (prefers-reduced-motion: reduce) {{ * {{ animation:none !important; transition:none !important; }} }}

/* Streamlit's own fixed toolbar: keep it above the content, readable, never overlapping our header */
[data-testid="stHeader"] {{ background:rgba(251,249,245,.94); backdrop-filter:blur(6px); z-index:999; height:3.5rem; }}

/* ---------- header (global, lightweight) ---------- */
.st-key-app_header {{
  overflow:visible; position:relative; z-index:5;
  background:{SURFACE}; border:1px solid {BORDER}; border-radius:{RADIUS};
  box-shadow:{SHADOW}; padding:.55rem .9rem; margin-bottom:.9rem; }}
/* header buttons: never truncate ("Acco…") or wrap labels */
.st-key-app_header [data-testid="stPopover"] > button,
.st-key-app_header [data-testid="stPopoverButton"],
.st-key-app_header button {{ width:100%; white-space:nowrap; min-height:2.5rem; }}
.st-key-app_header button p {{ white-space:nowrap; overflow:visible; text-overflow:clip; }}
.st-key-app_header [data-testid="stColumn"] {{ min-width:0; }}
.st-key-app_header [data-testid="stSelectbox"] {{ min-width:11rem; }}
.cc-chip {{ max-width:100%; overflow:hidden; text-overflow:ellipsis; }}
.cc-brand {{ display:flex; align-items:center; gap:.55rem; line-height:1.15; }}
.cc-brand .mark {{ font-size:1.6rem; }}
.cc-brand .name {{ font-weight:900; font-size:1.15rem; color:{PRIMARY_DARK}; letter-spacing:.02em; }}
.cc-brand .tag {{ font-size:.74rem; color:{GRAY}; font-style:italic; }}
.cc-chip {{ display:inline-flex; align-items:center; gap:.4rem; padding:.28rem .7rem; border-radius:999px;
  font-size:.82rem; font-weight:700; border:1px solid {BORDER}; background:{BG}; white-space:nowrap; }}
.cc-chip.live {{ color:{GREEN}; border-color:#B7DDB9; background:#F0FAF1; }}
.cc-chip.off {{ color:{GRAY}; }}
.cc-chip.warn {{ color:{AMBER}; border-color:#F0C896; background:#FFF8F0; }}

/* ---------- page header & breadcrumbs ---------- */
.cc-crumbs {{ font-size:.82rem; color:{GRAY}; margin-bottom:.15rem; }}
.cc-crumbs b {{ color:{NAVY}; font-weight:600; }}
.cc-sub {{ color:{GRAY}; font-size:1.02rem; margin:-.35rem 0 1rem 0; max-width:62rem; }}

/* ---------- cards ---------- */
.cc-card {{ background:{SURFACE}; border:1px solid {BORDER}; border-radius:{RADIUS};
  box-shadow:{SHADOW}; padding:1rem 1.15rem; height:100%; }}
.cc-card h4 {{ margin:.1rem 0 .3rem 0; font-size:1.05rem; }}
.cc-card p {{ margin:0; color:{GRAY}; font-size:.92rem; }}
.cc-card .ico {{ font-size:1.6rem; }}
.cc-insight {{ border-left:5px solid {AMBER}; }}
.cc-insight.success {{ border-left-color:{GREEN}; }} .cc-insight.danger {{ border-left-color:{RED}; }}
.cc-insight.info {{ border-left-color:{BLUE}; }}
.cc-hero {{ background:linear-gradient(120deg,#FFF1E2 0%,#FDE3C5 55%,#F6D5AE 100%);
  border:1px solid #EBC796; border-radius:18px; padding:1.5rem 1.6rem; margin-bottom:1rem; }}
.cc-hero h1 {{ margin:0 0 .3rem 0; }}
.cc-hero p {{ font-size:1.05rem; max-width:46rem; margin:0 0 .6rem 0; }}
.cc-disclaimer {{ background:#FFF8EC; border-left:5px solid {AMBER}; border-radius:8px;
  padding:.6rem .9rem; font-size:.88rem; color:{NAVY}; }}
.cc-empty {{ text-align:center; padding:2rem 1rem; color:{GRAY}; background:{SURFACE};
  border:1px dashed {BORDER}; border-radius:{RADIUS}; }}

/* ---------- Streamlit widgets ---------- */
[data-testid="stMetric"] {{ background:{SURFACE}; border:1px solid {BORDER}; border-radius:{RADIUS};
  padding:.8rem 1rem; box-shadow:{SHADOW}; }}
[data-testid="stMetricLabel"] p {{ font-size:.82rem !important; color:{GRAY} !important; }}
[data-testid="stMetricValue"] {{ font-weight:800 !important; color:{NAVY} !important; }}
.stTabs [data-baseweb="tab-list"] {{ gap:6px; flex-wrap:wrap; }}
.stTabs [data-baseweb="tab"] {{ background:#EFE9DF; border-radius:10px 10px 0 0; padding:8px 16px; color:{NAVY}; }}
.stTabs [aria-selected="true"] {{ background:{ACCENT}; color:{NAVY}; font-weight:700; }}
div.stButton > button, .stDownloadButton > button, div[data-testid="stFormSubmitButton"] > button,
a[data-testid="stBaseLinkButton-secondary"], a[data-testid="stPageLink-NavLink"] {{
  border-radius:10px; font-weight:600; }}
div.stButton > button[kind="primary"], div[data-testid="stFormSubmitButton"] > button[kind="primaryFormSubmit"],
.stDownloadButton > button[kind="primary"] {{
  background:{PRIMARY}; color:#FFFFFF; border:1px solid {PRIMARY}; }}
div.stButton > button[kind="primary"]:hover, div[data-testid="stFormSubmitButton"] > button[kind="primaryFormSubmit"]:hover {{
  background:{PRIMARY_DARK}; border-color:{PRIMARY_DARK}; }}
div.stButton > button[kind="secondary"], .stDownloadButton > button {{ border:1.5px solid {PRIMARY}; color:{PRIMARY_DARK}; }}
div.stButton > button[kind="secondary"]:hover, .stDownloadButton > button:hover {{ background:{PRIMARY}; color:#FFF; }}
[data-testid="stSidebar"] {{ background:{SURFACE}; border-right:1px solid {BORDER}; }}
[data-testid="stSidebarNav"] a {{ border-radius:8px; }}
[data-testid="stVerticalBlockBorderWrapper"] {{ border-radius:{RADIUS}; }}

/* ---------- understand-this-page panel ---------- */
.insight-card {{ background:#FFF8F0; border:1.5px solid #F0C896; border-radius:16px; padding:18px 22px; }}
.insight-plain {{ background:#EAF7EC; border-left:5px solid {GREEN}; border-radius:10px;
  padding:14px 18px; margin-top:12px; }}
.insight-num {{ background:{SURFACE}; border:1px solid {BORDER}; border-radius:12px; padding:10px 14px; margin:4px 0; }}
.insight-num b {{ color:{PRIMARY_DARK}; }}

/* ---------- footer ---------- */
.st-key-app_footer {{ margin-top:2.5rem; padding:1rem 1.2rem; border-top:1px solid {BORDER};
  background:{SURFACE}; border-radius:{RADIUS}; font-size:.86rem; color:{GRAY}; }}
.st-key-app_footer a {{ color:{PRIMARY_DARK}; text-decoration:underline; }}

/* ---------- responsive ---------- */
@media (max-width: 1100px) {{
  .st-key-app_header [data-testid="stHorizontalBlock"] {{ flex-wrap:wrap; gap:.5rem; }}
  .st-key-app_header [data-testid="stColumn"] {{ min-width:30% !important; flex:1 1 30% !important; }}
  .st-key-app_header [data-testid="stColumn"]:first-child {{ flex-basis:100% !important; }}
}}
@media (max-width: 900px) {{
  .st-key-app_header [data-testid="stColumn"] {{ min-width:46% !important; flex:1 1 46% !important; }}
  .cc-hero {{ padding:1.1rem; }}
}}
@media (max-width: 640px) {{
  .cc-brand .tag {{ display:none; }}
  .block-container, [data-testid="stMainBlockContainer"] {{ padding-top:4rem; }}
  [data-testid="stMetricValue"] {{ font-size:1.4rem !important; }}
}}
</style>
"""

MARKDOWN_BADGE = ("<span style='background:{bg};color:white;padding:2px 10px;"
                  "border-radius:10px;font-size:0.75em;font-weight:600'>{text}</span>")


def freshness_badge(kind: str) -> str:
    colors = {"LIVE": GREEN, "DELAYED": AMBER, "MONTHLY": BLUE, "QUARTERLY": BLUE,
              "ESTIMATE": AMBER, "FORECAST": PURPLE, "STALE": RED, "UNAVAILABLE": GRAY,
              "PARTIAL": AMBER, "OFFLINE": GRAY}
    return MARKDOWN_BADGE.format(bg=colors.get(kind, GRAY), text=kind)
