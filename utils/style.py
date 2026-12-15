"""Tema tampilan: hijau, putih, dan sedikit cokelat."""
import streamlit as st

HIJAU = "#2E7D32"
HIJAU_TUA = "#1B5E20"
HIJAU_MUDA = "#F1F8E9"
COKELAT = "#6D4C41"

_CSS = f"""
<style>
#MainMenu, footer {{visibility: hidden;}}
.block-container {{padding-top: 2rem; padding-bottom: 2rem; max-width: 1300px;}}
h1, h2, h3 {{color: {HIJAU_TUA};}}

/* Sidebar */
section[data-testid="stSidebar"] {{
    background: linear-gradient(180deg, {HIJAU_TUA} 0%, {HIJAU} 100%);
}}
section[data-testid="stSidebar"] * {{color: #FFFFFF !important;}}
section[data-testid="stSidebar"] .stButton > button {{
    background: {COKELAT}; border: none; color: #FFFFFF !important; width: 100%;
}}
section[data-testid="stSidebar"] .stButton > button:hover {{background: #4E342E;}}
.brand {{font-size: 1.35rem; font-weight: 700; line-height: 1.2; margin-bottom: .2rem;}}
.brand-sub {{font-size: .8rem; opacity: .85; margin-bottom: 1rem;}}
.user-card {{
    background: rgba(255,255,255,.14); border-radius: 12px;
    padding: .7rem .9rem; margin-bottom: 1rem; font-size: .9rem;
}}
.user-card b {{font-size: 1rem;}}

/* Kartu statistik (dipakai di Dashboard) */
.stat-card {{
    background: #FFFFFF; border-left: 6px solid {HIJAU}; border-radius: 12px;
    padding: 1rem 1.2rem; box-shadow: 0 2px 8px rgba(0,0,0,.08);
}}
.stat-card .label {{color: {COKELAT}; font-size: .85rem; font-weight: 600;}}
.stat-card .value {{color: {HIJAU_TUA}; font-size: 1.8rem; font-weight: 700;}}
.stat-card .sub {{color: #7B6A62; font-size: .78rem; margin-top: .1rem;}}
.stat-card {{margin-bottom: .6rem;}}

/* Tombol utama */
.stButton > button[kind="primary"], .stFormSubmitButton > button {{
    background: {HIJAU}; border: none; color: #FFFFFF;
}}
.stButton > button[kind="primary"]:hover, .stFormSubmitButton > button:hover {{
    background: {HIJAU_TUA}; color: #FFFFFF;
}}

/* Halaman login */
.login-title {{text-align: center; color: {HIJAU_TUA}; font-weight: 800; font-size: 2rem; margin-bottom: 0;}}
.login-sub {{text-align: center; color: {COKELAT}; margin-bottom: 1.5rem;}}

@media (max-width: 640px) {{
    .block-container {{padding-left: 1rem; padding-right: 1rem;}}
    .stat-card .value {{font-size: 1.4rem;}}
}}
</style>
"""


def inject_css():
    st.markdown(_CSS, unsafe_allow_html=True)


def stat_card(label: str, value: str, sub: str = "", icon: str = ""):
    """Kartu statistik untuk Dashboard."""
    sub_html = f"<div class='sub'>{sub}</div>" if sub else ""
    st.markdown(
        f"<div class='stat-card'><div class='label'>{icon} {label}</div>"
        f"<div class='value'>{value}</div>{sub_html}</div>",
        unsafe_allow_html=True,
    )
