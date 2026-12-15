"""Halaman Dashboard: kartu statistik, grafik, dan ringkasan aktivitas (menyesuaikan role)."""
from datetime import date, timedelta

import pandas as pd
import streamlit as st

from auth.auth import current_user
from database.connection import fetch_one, query_df
from utils.helpers import format_angka, format_rupiah, format_tanggal
from utils.style import stat_card

WARNA = ["#2E7D32", "#8D6E63", "#66BB6A", "#A1887F", "#1B5E20", "#BCAAA4"]


def _angka(sql: str, params=None, kolom: str = "n"):
    row = fetch_one(sql, params)
    nilai = row[kolom] if row and row[kolom] is not None else 0
    return float(nilai)


def _deret_harian(df: pd.DataFrame, kolom_tanggal: str, awal: date, akhir: date) -> pd.DataFrame:
    """Lengkapi semua tanggal pada rentang (hari tanpa data bernilai 0)."""
    semua = pd.date_range(awal, akhir, freq="D")
    df = df.copy()
    df[kolom_tanggal] = pd.to_datetime(df[kolom_tanggal])
    return df.set_index(kolom_tanggal).reindex(semua, fill_value=0)


# ---------------- kartu statistik ----------------
def _kartu(role: str):
    sapi = fetch_one("SELECT COUNT(*) AS total, SUM(status_sapi = 'aktif') AS aktif FROM Sapi")
    total_sapi, aktif = int(sapi["total"]), int(sapi["aktif"] or 0)
    total_kandang = int(_angka("SELECT COUNT(*) AS n FROM Kandang"))
    total_pakan = int(_angka("SELECT COUNT(*) AS n FROM Jenis_Pakan"))
    total_produksi = _angka("SELECT COALESCE(SUM(volume_susu), 0) AS n FROM Detail_Produksi_Susu")

    c = st.columns(4)
    with c[0]:
        stat_card("Total Sapi", str(total_sapi), f"{aktif} berstatus aktif", "🐄")
    with c[1]:
        stat_card("Total Kandang", str(total_kandang), icon="🏠")
    with c[2]:
        stat_card("Jenis Pakan", str(total_pakan), icon="🌾")
    with c[3]:
        stat_card("Total Produksi Susu", f"{format_angka(total_produksi)} L", icon="🥛")

    stok = _angka("SELECT COALESCE(SUM(volume_susu), 0) AS n FROM Ras_Sapi")
    sakit = int(_angka(
        "SELECT COUNT(*) AS n FROM Pemeriksaan_Kesehatan pk "
        "WHERE pk.kondisi_sapi = 'Sakit' AND pk.id_pemeriksaan = "
        "(SELECT MAX(x.id_pemeriksaan) FROM Pemeriksaan_Kesehatan x WHERE x.id_sapi = pk.id_sapi)"
    ))
    vaksin = int(_angka(
        "SELECT COUNT(*) AS n FROM Vaksinasi v WHERE v.jadwal_vaksin_berikutnya IS NOT NULL "
        "AND v.jadwal_vaksin_berikutnya <= DATE_ADD(CURDATE(), INTERVAL 60 DAY) "
        "AND NOT EXISTS (SELECT 1 FROM Vaksinasi x WHERE x.id_sapi = v.id_sapi AND x.nama_vaksin = v.nama_vaksin "
        "AND x.id_vaksinasi > v.id_vaksinasi AND x.tanggal_vaksinasi >= v.tanggal_vaksinasi)"
    ))

    c = st.columns(4)
    if role == "admin":
        penjualan = fetch_one(
            "SELECT COALESCE(SUM(total_harga), 0) AS total, COUNT(*) AS trx, "
            "COALESCE(SUM(status_penjualan = 'belum lunas'), 0) AS belum FROM Penjualan"
        )
        pabrik = int(_angka("SELECT COUNT(*) AS n FROM Pabrik_Pelanggan"))
        with c[0]:
            stat_card("Total Penjualan", format_rupiah(penjualan["total"]),
                      f"{penjualan['trx']} transaksi, {int(penjualan['belum'])} belum lunas", "💰")
        with c[1]:
            stat_card("Pabrik Pelanggan", str(pabrik), icon="🏭")
        with c[2]:
            stat_card("Stok Susu", f"{format_angka(stok)} L", "produksi dikurangi penjualan", "📦")
        with c[3]:
            stat_card("Sapi Sakit", str(sakit), f"{vaksin} vaksin jatuh tempo ≤ 60 hari", "🩺")
    elif role == "peternak":
        terakhir = fetch_one(
            "SELECT p.tanggal_produksi AS tgl, SUM(d.volume_susu) AS vol FROM Produksi_Susu p "
            "JOIN Detail_Produksi_Susu d ON d.id_produksi = p.id_produksi "
            "WHERE p.tanggal_produksi = (SELECT MAX(tanggal_produksi) FROM Produksi_Susu) "
            "GROUP BY p.tanggal_produksi"
        )
        with c[0]:
            stat_card("Stok Susu", f"{format_angka(stok)} L", icon="📦")
        with c[1]:
            if terakhir:
                stat_card("Produksi Terakhir", f"{format_angka(terakhir['vol'])} L",
                          f"tanggal {format_tanggal(terakhir['tgl'])}", "📈")
            else:
                stat_card("Produksi Terakhir", "0 L", "belum ada data", "📈")
    else:  # dokter hewan
        with c[0]:
            stat_card("Sapi Sakit", str(sakit), "kondisi terakhir: Sakit", "🩺")
        with c[1]:
            stat_card("Vaksin Terjadwal", str(vaksin), "jatuh tempo ≤ 60 hari (termasuk terlambat)", "💉")


# ---------------- grafik ----------------
def _grafik_produksi(awal: date, akhir: date):
    st.subheader("🥛 Produksi Susu per Hari (liter)")
    df = query_df(
        "SELECT p.tanggal_produksi AS tanggal, r.nama_ras AS ras, SUM(d.volume_susu) AS volume "
        "FROM Produksi_Susu p "
        "JOIN Detail_Produksi_Susu d ON d.id_produksi = p.id_produksi "
        "JOIN Ras_Sapi r ON r.id_ras = d.id_ras "
        "WHERE p.tanggal_produksi BETWEEN %s AND %s GROUP BY p.tanggal_produksi, r.nama_ras",
        (awal, akhir),
    )
    if df.empty:
        st.info("Belum ada data produksi pada periode ini.")
        return
    pivot = df.pivot_table(index="tanggal", columns="ras", values="volume", aggfunc="sum", fill_value=0)
    pivot = _deret_harian(pivot.reset_index(), "tanggal", awal, akhir)
    st.bar_chart(pivot, color=WARNA[: len(pivot.columns)], height=300)


def _grafik_penjualan(awal: date, akhir: date):
    st.subheader("💰 Penjualan Susu per Hari (Rp)")
    df = query_df(
        "SELECT tanggal_penjualan AS tanggal, SUM(total_harga) AS total "
        "FROM Penjualan WHERE tanggal_penjualan BETWEEN %s AND %s GROUP BY tanggal_penjualan",
        (awal, akhir),
    )
    if df.empty:
        st.info("Belum ada data penjualan pada periode ini.")
        return
    df = _deret_harian(df, "tanggal", awal, akhir)
    st.bar_chart(df, color=[WARNA[1]], height=300)


def _tabel_stok():
    st.subheader("📦 Stok Susu per Ras")
    df = query_df("SELECT nama_ras AS Ras, volume_susu AS `Stok (liter)` FROM Ras_Sapi ORDER BY nama_ras")
    st.dataframe(df, hide_index=True, width="stretch")


# ---------------- ringkasan aktivitas ----------------
def _aktivitas(role: str) -> pd.DataFrame:
    baris = []

    if role in ("admin", "peternak"):
        for r in query_df(
            "SELECT pp.tanggal AS tgl, jp.nama_pakan, pp.jumlah, jp.satuan, k.nama_kandang, u.nama_pengguna AS oleh "
            "FROM Pemberian_Pakan pp JOIN Jenis_Pakan jp ON jp.id_pakan = pp.id_pakan "
            "JOIN Kandang k ON k.id_kandang = pp.id_kandang "
            "JOIN Pengguna u ON u.id_pengguna = pp.id_pengguna ORDER BY pp.tanggal DESC LIMIT 10"
        ).to_dict("records"):
            baris.append((r["tgl"], "🥬 Pemberian pakan",
                          f"{r['nama_pakan']} {format_angka(r['jumlah'])} {r['satuan'] or ''} → {r['nama_kandang']}", r["oleh"]))
        for r in query_df(
            "SELECT p.tanggal_produksi AS tgl, p.sesi, SUM(d.volume_susu) AS vol, u.nama_pengguna AS oleh "
            "FROM Produksi_Susu p JOIN Detail_Produksi_Susu d ON d.id_produksi = p.id_produksi "
            "JOIN Pengguna u ON u.id_pengguna = p.id_pengguna "
            "GROUP BY p.id_produksi, p.tanggal_produksi, p.sesi, u.nama_pengguna "
            "ORDER BY p.tanggal_produksi DESC, p.id_produksi DESC LIMIT 10"
        ).to_dict("records"):
            baris.append((r["tgl"], "🥛 Produksi susu", f"Sesi {r['sesi']}: {format_angka(r['vol'])} liter", r["oleh"]))

    if role in ("admin", "dokter_hewan"):
        for r in query_df(
            "SELECT pk.tanggal_pemeriksaan AS tgl, s.kode_sapi, pk.diagnosis, pk.kondisi_sapi, u.nama_pengguna AS oleh "
            "FROM Pemeriksaan_Kesehatan pk JOIN Sapi s ON s.id_sapi = pk.id_sapi "
            "JOIN Pengguna u ON u.id_pengguna = pk.id_pengguna ORDER BY pk.tanggal_pemeriksaan DESC LIMIT 10"
        ).to_dict("records"):
            baris.append((r["tgl"], "🩺 Pemeriksaan kesehatan",
                          f"{r['kode_sapi']}: {r['diagnosis'] or '-'} ({r['kondisi_sapi'] or '-'})", r["oleh"]))
        for r in query_df(
            "SELECT v.tanggal_vaksinasi AS tgl, s.kode_sapi, v.nama_vaksin, u.nama_pengguna AS oleh "
            "FROM Vaksinasi v JOIN Sapi s ON s.id_sapi = v.id_sapi "
            "JOIN Pengguna u ON u.id_pengguna = v.id_pengguna ORDER BY v.tanggal_vaksinasi DESC LIMIT 10"
        ).to_dict("records"):
            baris.append((r["tgl"], "💉 Vaksinasi", f"{r['kode_sapi']}: {r['nama_vaksin']}", r["oleh"]))

    if role == "admin":
        for r in query_df(
            "SELECT pj.tanggal_penjualan AS tgl, pf.nama_pabrik, pj.total_harga, pj.status_penjualan, u.nama_pengguna AS oleh "
            "FROM Penjualan pj JOIN Pabrik_Pelanggan pf ON pf.id_pabrik = pj.id_pabrik "
            "JOIN Pengguna u ON u.id_pengguna = pj.id_pengguna ORDER BY pj.tanggal_penjualan DESC LIMIT 10"
        ).to_dict("records"):
            baris.append((r["tgl"], "💰 Penjualan susu",
                          f"{r['nama_pabrik']}: {format_rupiah(r['total_harga'])} ({r['status_penjualan']})", r["oleh"]))

    df = pd.DataFrame(baris, columns=["tgl", "Aktivitas", "Keterangan", "Oleh"])
    if df.empty:
        return df
    df = df.sort_values("tgl", ascending=False).head(10)
    df["Tanggal"] = df["tgl"].map(format_tanggal)
    return df[["Tanggal", "Aktivitas", "Keterangan", "Oleh"]]


def _peringatan_kesehatan():
    st.subheader("🩺 Perlu Perhatian")
    sakit = query_df(
        "SELECT s.kode_sapi AS Sapi, pk.diagnosis AS Diagnosis, pk.tanggal_pemeriksaan AS Tanggal "
        "FROM Pemeriksaan_Kesehatan pk JOIN Sapi s ON s.id_sapi = pk.id_sapi "
        "WHERE pk.kondisi_sapi = 'Sakit' AND pk.id_pemeriksaan = "
        "(SELECT MAX(x.id_pemeriksaan) FROM Pemeriksaan_Kesehatan x WHERE x.id_sapi = pk.id_sapi) "
        "ORDER BY pk.tanggal_pemeriksaan DESC"
    )
    if sakit.empty:
        st.success("Tidak ada sapi yang berstatus sakit.")
    else:
        sakit["Tanggal"] = sakit["Tanggal"].map(format_tanggal)
        st.dataframe(sakit, hide_index=True, width="stretch")

    vaksin = query_df(
        "SELECT s.kode_sapi AS Sapi, v.nama_vaksin AS Vaksin, v.jadwal_vaksin_berikutnya AS Jadwal "
        "FROM Vaksinasi v JOIN Sapi s ON s.id_sapi = v.id_sapi "
        "WHERE v.jadwal_vaksin_berikutnya IS NOT NULL "
        "AND v.jadwal_vaksin_berikutnya <= DATE_ADD(CURDATE(), INTERVAL 60 DAY) "
        "AND NOT EXISTS (SELECT 1 FROM Vaksinasi x WHERE x.id_sapi = v.id_sapi AND x.nama_vaksin = v.nama_vaksin "
        "AND x.id_vaksinasi > v.id_vaksinasi AND x.tanggal_vaksinasi >= v.tanggal_vaksinasi) "
        "ORDER BY v.jadwal_vaksin_berikutnya"
    )
    if vaksin.empty:
        st.info("Tidak ada jadwal vaksin dalam 60 hari ke depan.")
    else:
        vaksin["Status"] = vaksin["Jadwal"].map(lambda d: "Terlambat" if d < date.today() else "Segera")
        vaksin["Jadwal"] = vaksin["Jadwal"].map(format_tanggal)
        st.dataframe(vaksin, hide_index=True, width="stretch")


# ---------------- halaman utama ----------------
def render():
    user = current_user()
    role = user["role"]

    st.title("📊 Dashboard")
    st.caption(f"Selamat datang, **{user['nama']}**. Ringkasan peternakan per {format_tanggal(date.today())}.")

    hari_ini = date.today()
    _kartu(role)

    st.markdown("---")
    pilihan = st.radio("Periode grafik", ["7 hari", "30 hari", "90 hari"], index=1, horizontal=True)
    jumlah_hari = int(pilihan.split()[0])
    awal = hari_ini - timedelta(days=jumlah_hari - 1)

    if role == "admin":
        kiri, kanan = st.columns(2)
        with kiri:
            _grafik_produksi(awal, hari_ini)
        with kanan:
            _grafik_penjualan(awal, hari_ini)
    else:
        _grafik_produksi(awal, hari_ini)

    st.markdown("---")
    kiri, kanan = st.columns([3, 2])
    with kiri:
        st.subheader("🕒 Ringkasan Aktivitas Terbaru")
        aktivitas = _aktivitas(role)
        if aktivitas.empty:
            st.info("Belum ada aktivitas tercatat.")
        else:
            st.dataframe(aktivitas, hide_index=True, width="stretch")
    with kanan:
        if role in ("admin", "peternak"):
            _tabel_stok()
        if role in ("admin", "dokter_hewan"):
            _peringatan_kesehatan()
