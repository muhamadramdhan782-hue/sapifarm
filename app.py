"""SapiFarm Management System - file utama (login, sidebar, dan routing halaman)."""
import html
import importlib

import streamlit as st

st.set_page_config(
    page_title="SapiFarm Management System",
    page_icon="🐄",
    layout="wide",
    initial_sidebar_state="expanded",
)

from auth.auth import current_user, is_logged_in, logout  # noqa: E402
from auth.login_page import render_login  # noqa: E402
from auth.permissions import allowed_menus, can_access, get_menu  # noqa: E402
from database.connection import test_connection  # noqa: E402
from utils.style import inject_css  # noqa: E402

ROLE_LABEL = {"admin": "Administrator", "peternak": "Peternak", "dokter_hewan": "Dokter Hewan"}


def cek_database() -> bool:
    if st.session_state.get("db_ok"):
        return True
    ok, pesan = test_connection()
    if ok:
        st.session_state["db_ok"] = True
        return True
    st.error(f"❌ {pesan}")
    st.caption("Periksa DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME, dan DB_SSL pada Streamlit App Settings → Secrets.")
    if st.button("Coba lagi"):
        st.rerun()
    return False


def tampilkan_halaman(menu):
    """Muat views/<modul>.py dan panggil render(); jika belum dibuat tampilkan placeholder."""
    if not can_access(current_user()["role"], menu.key):
        st.error("🚫 Anda tidak memiliki hak akses ke halaman ini.")
        return
    modul = importlib.import_module(f"views.{menu.module}")
    if hasattr(modul, "render"):
        modul.render()
        return
    st.title(f"{menu.icon} {menu.label}")
    st.info("Halaman ini akan dibuat pada tahap berikutnya.")
    if menu.key == "dashboard":
        user = current_user()
        st.success(
            f"Login berhasil sebagai **{user['nama']}** ({ROLE_LABEL.get(user['role'], user['role'])}). "
            "Koneksi database dan autentikasi bcrypt sudah berfungsi."
        )


def main():
    inject_css()
    if not cek_database():
        return
    if not is_logged_in():
        render_login()
        return

    user = current_user()
    menus = allowed_menus(user["role"])
    with st.sidebar:
        st.markdown("<div class='brand'>🐄 SapiFarm</div>", unsafe_allow_html=True)
        st.markdown("<div class='brand-sub'>Management System</div>", unsafe_allow_html=True)
        st.markdown(
            f"<div class='user-card'><b>{html.escape(user['nama'])}</b><br>"
            f"{html.escape(ROLE_LABEL.get(user['role'], user['role']))}</div>",
            unsafe_allow_html=True,
        )
        pilihan = st.radio(
            "Menu",
            [m.key for m in menus],
            format_func=lambda k: f"{get_menu(k).icon}  {get_menu(k).label}",
            label_visibility="collapsed",
            key="menu_aktif",
        )
        st.markdown("---")
        if st.button("🚪 Logout"):
            logout()
            st.rerun()

    tampilkan_halaman(get_menu(pilihan))


main()
