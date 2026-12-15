"""Fungsi bantuan: notifikasi dan format tampilan."""
from datetime import date, datetime, timedelta

import streamlit as st


def notify_success(pesan: str):
    st.toast(pesan, icon="✅")


def notify_error(pesan: str):
    st.toast(pesan, icon="❌")


def notify_warning(pesan: str):
    st.toast(pesan, icon="⚠️")


def format_rupiah(nilai) -> str:
    try:
        return "Rp " + f"{float(nilai):,.0f}".replace(",", ".")
    except (TypeError, ValueError):
        return "Rp 0"


def format_angka(nilai, desimal: int = 2) -> str:
    try:
        teks = f"{float(nilai):,.{desimal}f}"
    except (TypeError, ValueError):
        return "0"
    return teks.replace(",", "X").replace(".", ",").replace("X", ".")


def format_tanggal(nilai) -> str:
    if isinstance(nilai, (date, datetime)):
        return nilai.strftime("%d-%m-%Y")
    return str(nilai) if nilai else "-"


def flash(pesan: str, jenis: str = "success"):
    """Simpan notifikasi untuk ditampilkan setelah halaman dimuat ulang (st.rerun)."""
    st.session_state["_flash"] = (jenis, pesan)


def show_flash():
    item = st.session_state.pop("_flash", None)
    if not item:
        return
    jenis, pesan = item
    icon = {"success": "✅", "error": "❌", "warning": "⚠️"}.get(jenis, "ℹ️")
    st.toast(pesan, icon=icon)


def pilih_rentang(key: str, hari: int = 30, label: str = "Periode tanggal"):
    """Pilih rentang tanggal. Mengembalikan (awal, akhir) atau None jika belum lengkap."""
    akhir = date.today()
    nilai = st.date_input(label, value=(akhir - timedelta(days=hari), akhir), key=key, format="DD-MM-YYYY")
    if not isinstance(nilai, (tuple, list)) or len(nilai) != 2:
        st.info("Pilih tanggal awal dan tanggal akhir.")
        return None
    return nilai[0], nilai[1]
