"""Tampilan halaman login."""
import streamlit as st

from auth.auth import login, sisa_kunci


def render_login():
    _, tengah, _ = st.columns([1, 1.3, 1])
    with tengah:
        st.markdown("<div style='height:3rem'></div>", unsafe_allow_html=True)
        st.markdown("<div class='login-title'>🐄 SapiFarm</div>", unsafe_allow_html=True)
        st.markdown(
            "<div class='login-sub'>Management System · Pengelolaan Peternakan Sapi Perah</div>",
            unsafe_allow_html=True,
        )
        with st.form("form_login"):
            username = st.text_input("Username", placeholder="Masukkan username")
            password = st.text_input("Password", type="password", placeholder="Masukkan password")
            kirim = st.form_submit_button("Masuk", use_container_width=True)

        if kirim:
            berhasil, pesan = login(username, password)
            if berhasil:
                st.toast(pesan, icon="✅")
                st.rerun()
            else:
                st.error(pesan)
        elif sisa_kunci() > 0:
            st.warning(f"Login dikunci sementara, coba lagi dalam {sisa_kunci()} detik.")
