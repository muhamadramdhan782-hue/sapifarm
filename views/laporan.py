"""Laporan: produksi susu, penjualan, pemberian pakan, kesehatan sapi, vaksinasi, dan pengobatan.
Filter tanggal, ringkasan, dan ekspor ke Excel/CSV (Pandas). Laporan yang tampil mengikuti role."""
from dataclasses import dataclass, field
from datetime import date

import pandas as pd
import streamlit as st

from auth.auth import current_user
from database.connection import query_df
from utils.export import to_csv_bytes, to_excel_bytes
from utils.helpers import format_angka, format_rupiah, format_tanggal, pilih_rentang
from views.kesehatan import SUDAH_DIULANG, status_jadwal
from views.produksi_susu import laporan_produksi

ADMIN, PETERNAK, DOKTER = "admin", "peternak", "dokter_hewan"


@dataclass
class Laporan:
    judul: str
    df: pd.DataFrame
    format_kolom: dict = field(default_factory=dict)   # kolom -> tanggal | angka | bulat | rupiah
    kolom_total: list = field(default_factory=list)
    ringkasan: list = field(default_factory=list)       # [(label, nilai teks)]
    tambahan: list = field(default_factory=list)        # [(judul, DataFrame tampil)]


def _bulat(v):
    return f"{int(v):,}".replace(",", ".")


FORMATTER = {"tanggal": format_tanggal, "angka": format_angka, "rupiah": format_rupiah, "bulat": _bulat}


def tampilkan(df: pd.DataFrame, format_kolom: dict) -> pd.DataFrame:
    """Salinan tabel untuk tampilan layar (angka/tanggal diformat). Data ekspor tetap numerik."""
    t = df.copy()
    for kolom, jenis in format_kolom.items():
        if kolom in t:
            t[kolom] = t[kolom].map(lambda v, f=FORMATTER[jenis]: "-" if v is None or (not isinstance(v, date) and pd.isna(v)) else f(v))
    return t


def _opsi_sapi():
    return query_df("SELECT id_sapi, kode_sapi FROM Sapi ORDER BY kode_sapi").to_dict("records")


def _pilih(label, key, opsi, semua):
    """Selectbox filter dengan pilihan 'Semua'. opsi: [(nilai, teks)]."""
    nilai = [None] + [o[0] for o in opsi]
    teks = {None: semua, **dict(opsi)}
    return st.selectbox(label, nilai, key=key, format_func=lambda v: teks[v])


# ------------------------------------------------------------------ produksi susu
def _ui_produksi():
    c = st.columns(3)
    ras = query_df("SELECT id_ras, nama_ras FROM Ras_Sapi ORDER BY nama_ras").to_dict("records")
    with c[0]:
        bentuk = st.selectbox("Bentuk laporan", ["Rincian", "Rekap Harian", "Rekap Mingguan", "Rekap Bulanan"], key="lap_prod_bentuk")
    with c[1]:
        r = _pilih("Ras", "lap_prod_ras", [(int(x["id_ras"]), x["nama_ras"]) for x in ras], "Semua ras")
    with c[2]:
        sesi = _pilih("Sesi", "lap_prod_sesi", [("pagi", "Pagi"), ("sore", "Sore")], "Semua sesi")
    return {"tampilan": bentuk, "ras": r, "sesi": sesi}


def _build_produksi(awal, akhir, f) -> Laporan:
    cond, params = ["p.tanggal_produksi BETWEEN %s AND %s"], [awal, akhir]
    if f["ras"]: cond.append("d.id_ras = %s"); params.append(f["ras"])
    if f["sesi"]: cond.append("p.sesi = %s"); params.append(f["sesi"])
    df = query_df("SELECT p.id_produksi, p.tanggal_produksi AS tanggal, p.sesi, r.nama_ras AS ras, d.volume_susu AS volume, "
                  "u.nama_pengguna AS oleh FROM Produksi_Susu p JOIN Detail_Produksi_Susu d ON d.id_produksi = p.id_produksi "
                  "JOIN Ras_Sapi r ON r.id_ras = d.id_ras JOIN Pengguna u ON u.id_pengguna = p.id_pengguna "
                  f"WHERE {' AND '.join(cond)} ORDER BY p.tanggal_produksi, p.id_produksi, r.nama_ras", params)
    if df.empty:
        return Laporan("Laporan Produksi Susu", pd.DataFrame())
    total = float(df["volume"].sum())
    sesi = df[["tanggal", "sesi"]].drop_duplicates().shape[0]
    ringkasan = [("Total produksi", f"{format_angka(total)} L"), ("Jumlah sesi", str(sesi)),
                 ("Rata-rata per sesi", f"{format_angka(total / sesi)} L")]
    per_ras = df.groupby("ras", as_index=False)["volume"].sum().rename(columns={"ras": "Ras", "volume": "Total (L)"})
    per_ras["Total (L)"] = per_ras["Total (L)"].map(format_angka)
    if f["tampilan"] == "Rincian":
        out = df.assign(Sesi=df["sesi"].str.capitalize())[["tanggal", "Sesi", "ras", "volume", "oleh"]].rename(
            columns={"tanggal": "Tanggal", "ras": "Ras", "volume": "Volume (L)", "oleh": "Dicatat oleh"})
        return Laporan("Laporan Produksi Susu", out, {"Tanggal": "tanggal", "Volume (L)": "angka"}, ["Volume (L)"],
                       ringkasan, [("Total per ras", per_ras)])
    jenis = f["tampilan"].replace("Rekap ", "")
    rekap = laporan_produksi(df[["tanggal", "ras", "volume"]], jenis).reset_index().rename(columns={"periode": "Periode"})
    angka = [c for c in rekap.columns if c != "Periode"]
    return Laporan(f"Laporan Produksi Susu ({jenis})", rekap, {c: "angka" for c in angka}, angka, ringkasan, [("Total per ras", per_ras)])


# ------------------------------------------------------------------ penjualan
def _ui_penjualan():
    c = st.columns(2)
    pabrik = query_df("SELECT id_pabrik, nama_pabrik FROM Pabrik_Pelanggan ORDER BY nama_pabrik").to_dict("records")
    with c[0]:
        p = _pilih("Pabrik", "lap_jual_pabrik", [(int(x["id_pabrik"]), x["nama_pabrik"]) for x in pabrik], "Semua pabrik")
    with c[1]:
        s = _pilih("Status", "lap_jual_status", [("lunas", "Lunas"), ("belum lunas", "Belum lunas")], "Semua status")
    return {"pabrik": p, "status": s}


def _build_penjualan(awal, akhir, f) -> Laporan:
    cond, params = ["pj.tanggal_penjualan BETWEEN %s AND %s"], [awal, akhir]
    if f["pabrik"]: cond.append("pj.id_pabrik = %s"); params.append(f["pabrik"])
    if f["status"]: cond.append("pj.status_penjualan = %s"); params.append(f["status"])
    df = query_df("SELECT pj.id_penjualan AS id, pj.tanggal_penjualan AS tanggal, pf.nama_pabrik AS pabrik, r.nama_ras AS ras, "
                  "d.volume_liter AS volume, d.harga_per_liter AS harga, d.subtotal, pj.status_penjualan AS status, u.nama_pengguna AS oleh "
                  "FROM Penjualan pj JOIN Detail_Penjualan d ON d.id_penjualan = pj.id_penjualan "
                  "JOIN Pabrik_Pelanggan pf ON pf.id_pabrik = pj.id_pabrik JOIN Ras_Sapi r ON r.id_ras = d.id_ras "
                  "JOIN Pengguna u ON u.id_pengguna = pj.id_pengguna "
                  f"WHERE {' AND '.join(cond)} ORDER BY pj.tanggal_penjualan, pj.id_penjualan, r.nama_ras", params)
    if df.empty:
        return Laporan("Laporan Penjualan Susu", pd.DataFrame())
    belum = float(df.loc[df["status"] == "belum lunas", "subtotal"].sum())
    ringkasan = [("Jumlah transaksi", str(df["id"].nunique())), ("Total penjualan", format_rupiah(df["subtotal"].sum())),
                 ("Total volume", f"{format_angka(df['volume'].sum())} L"), ("Belum lunas", format_rupiah(belum))]
    out = df.assign(Status=df["status"].str.capitalize())[["id", "tanggal", "pabrik", "ras", "volume", "harga", "subtotal", "Status", "oleh"]].rename(
        columns={"id": "ID Transaksi", "tanggal": "Tanggal", "pabrik": "Pabrik", "ras": "Ras", "volume": "Volume (L)",
                 "harga": "Harga/Liter", "subtotal": "Subtotal", "oleh": "Dicatat oleh"})
    per_pabrik = df.groupby("pabrik").agg(Transaksi=("id", "nunique"), Volume=("volume", "sum"), Total=("subtotal", "sum")).reset_index()
    per_pabrik = per_pabrik.assign(Volume=per_pabrik["Volume"].map(lambda v: f"{format_angka(v)} L"),
                                   Total=per_pabrik["Total"].map(format_rupiah)).rename(columns={"pabrik": "Pabrik", "Volume": "Volume (L)"})
    return Laporan("Laporan Penjualan Susu", out,
                   {"Tanggal": "tanggal", "Volume (L)": "angka", "Harga/Liter": "rupiah", "Subtotal": "rupiah"},
                   ["Volume (L)", "Subtotal"], ringkasan, [("Rekap per pabrik", per_pabrik)])


# ------------------------------------------------------------------ pemberian pakan
def _ui_pakan():
    c = st.columns(2)
    kandang = query_df("SELECT id_kandang, nama_kandang FROM Kandang ORDER BY nama_kandang").to_dict("records")
    pakan = query_df("SELECT id_pakan, nama_pakan FROM Jenis_Pakan ORDER BY nama_pakan").to_dict("records")
    with c[0]:
        k = _pilih("Kandang", "lap_pakan_kandang", [(int(x["id_kandang"]), x["nama_kandang"]) for x in kandang], "Semua kandang")
    with c[1]:
        p = _pilih("Jenis pakan", "lap_pakan_pakan", [(int(x["id_pakan"]), x["nama_pakan"]) for x in pakan], "Semua jenis")
    return {"kandang": k, "pakan": p}


def _build_pakan(awal, akhir, f) -> Laporan:
    cond, params = ["pp.tanggal BETWEEN %s AND %s"], [awal, akhir]
    if f["kandang"]: cond.append("pp.id_kandang = %s"); params.append(f["kandang"])
    if f["pakan"]: cond.append("pp.id_pakan = %s"); params.append(f["pakan"])
    df = query_df("SELECT pp.tanggal, k.nama_kandang AS kandang, jp.nama_pakan AS pakan, pp.jumlah, jp.satuan, pp.keterangan AS waktu, "
                  "u.nama_pengguna AS oleh FROM Pemberian_Pakan pp JOIN Kandang k ON k.id_kandang = pp.id_kandang "
                  "JOIN Jenis_Pakan jp ON jp.id_pakan = pp.id_pakan JOIN Pengguna u ON u.id_pengguna = pp.id_pengguna "
                  f"WHERE {' AND '.join(cond)} ORDER BY pp.tanggal, pp.id_pemberian", params)
    if df.empty:
        return Laporan("Laporan Pemberian Pakan", pd.DataFrame())
    rekap = df.groupby(["pakan", "satuan"], as_index=False)["jumlah"].sum()
    rekap = rekap.assign(Total=[f"{format_angka(j)} {s or ''}".strip() for j, s in zip(rekap["jumlah"], rekap["satuan"])])[["pakan", "Total"]].rename(columns={"pakan": "Jenis Pakan"})
    out = df.rename(columns={"tanggal": "Tanggal", "kandang": "Kandang", "pakan": "Pakan", "jumlah": "Jumlah", "satuan": "Satuan",
                             "waktu": "Waktu", "oleh": "Dicatat oleh"})
    ringkasan = [("Jumlah catatan", str(len(df))), ("Jenis pakan terpakai", str(df["pakan"].nunique())), ("Kandang terlayani", str(df["kandang"].nunique()))]
    return Laporan("Laporan Pemberian Pakan", out, {"Tanggal": "tanggal", "Jumlah": "angka"}, [], ringkasan, [("Total per jenis pakan", rekap)])


# ------------------------------------------------------------------ kesehatan sapi (pemeriksaan)
def _ui_kesehatan():
    c = st.columns(2)
    with c[0]:
        s = _pilih("Sapi", "lap_sehat_sapi", [(int(x["id_sapi"]), x["kode_sapi"]) for x in _opsi_sapi()], "Semua sapi")
    with c[1]:
        k = _pilih("Kondisi", "lap_sehat_kondisi", [(x, x) for x in ("Baik", "Sakit", "Sembuh")], "Semua kondisi")
    return {"sapi": s, "kondisi": k}


def _build_kesehatan(awal, akhir, f) -> Laporan:
    cond, params = ["pk.tanggal_pemeriksaan BETWEEN %s AND %s"], [awal, akhir]
    if f["sapi"]: cond.append("pk.id_sapi = %s"); params.append(f["sapi"])
    if f["kondisi"]: cond.append("pk.kondisi_sapi = %s"); params.append(f["kondisi"])
    df = query_df("SELECT pk.tanggal_pemeriksaan AS tanggal, s.kode_sapi AS sapi, r.nama_ras AS ras, k.nama_kandang AS kandang, "
                  "pk.diagnosis, pk.kondisi_sapi AS kondisi, pk.catatan, u.nama_pengguna AS oleh FROM Pemeriksaan_Kesehatan pk "
                  "JOIN Sapi s ON s.id_sapi = pk.id_sapi JOIN Ras_Sapi r ON r.id_ras = s.id_ras JOIN Kandang k ON k.id_kandang = s.id_kandang "
                  f"JOIN Pengguna u ON u.id_pengguna = pk.id_pengguna WHERE {' AND '.join(cond)} ORDER BY pk.tanggal_pemeriksaan, pk.id_pemeriksaan", params)
    if df.empty:
        return Laporan("Laporan Kesehatan Sapi", pd.DataFrame())
    rekap = df.groupby("kondisi", as_index=False).size().rename(columns={"kondisi": "Kondisi", "size": "Jumlah"})
    out = df.rename(columns={"tanggal": "Tanggal", "sapi": "Sapi", "ras": "Ras", "kandang": "Kandang", "diagnosis": "Diagnosis",
                             "kondisi": "Kondisi", "catatan": "Catatan", "oleh": "Diperiksa oleh"})
    ringkasan = [("Jumlah pemeriksaan", str(len(df))), ("Sapi diperiksa", str(df["sapi"].nunique())), ("Berkondisi sakit", str(int((df["kondisi"] == "Sakit").sum())))]
    return Laporan("Laporan Kesehatan Sapi", out, {"Tanggal": "tanggal"}, [], ringkasan, [("Rekap per kondisi", rekap)])


# ------------------------------------------------------------------ vaksinasi
def _ui_vaksinasi():
    with st.columns(2)[0]:
        s = _pilih("Sapi", "lap_vaks_sapi", [(int(x["id_sapi"]), x["kode_sapi"]) for x in _opsi_sapi()], "Semua sapi")
    return {"sapi": s}


def _build_vaksinasi(awal, akhir, f) -> Laporan:
    cond, params = ["v.tanggal_vaksinasi BETWEEN %s AND %s"], [awal, akhir]
    if f["sapi"]: cond.append("v.id_sapi = %s"); params.append(f["sapi"])
    df = query_df("SELECT v.tanggal_vaksinasi AS tanggal, s.kode_sapi AS sapi, v.nama_vaksin AS vaksin, v.dosis, "
                  f"v.jadwal_vaksin_berikutnya AS jadwal, ({SUDAH_DIULANG}) AS diulang, v.keterangan, u.nama_pengguna AS oleh "
                  "FROM Vaksinasi v JOIN Sapi s ON s.id_sapi = v.id_sapi JOIN Pengguna u ON u.id_pengguna = v.id_pengguna "
                  f"WHERE {' AND '.join(cond)} ORDER BY v.tanggal_vaksinasi, v.id_vaksinasi", params)
    if df.empty:
        return Laporan("Laporan Vaksinasi", pd.DataFrame())
    df["status"] = [status_jadwal(j if pd.notna(j) else None, bool(d)) for j, d in zip(df["jadwal"], df["diulang"])]
    df["jadwal"] = df["jadwal"].map(lambda j: j if pd.notna(j) else None)
    out = df[["tanggal", "sapi", "vaksin", "dosis", "jadwal", "status", "keterangan", "oleh"]].rename(
        columns={"tanggal": "Tanggal", "sapi": "Sapi", "vaksin": "Vaksin", "dosis": "Dosis", "jadwal": "Jadwal Berikutnya",
                 "status": "Status Jadwal", "keterangan": "Keterangan", "oleh": "Dicatat oleh"})
    rekap = df.groupby("vaksin", as_index=False).size().rename(columns={"vaksin": "Vaksin", "size": "Jumlah"})
    ringkasan = [("Jumlah vaksinasi", str(len(df))), ("Sapi divaksin", str(df["sapi"].nunique())),
                 ("Jadwal terlambat", str(int((df["status"] == "⚠️ Terlambat").sum()))), ("Jadwal segera", str(int((df["status"] == "🔔 Segera").sum())))]
    return Laporan("Laporan Vaksinasi", out, {"Tanggal": "tanggal", "Jadwal Berikutnya": "tanggal"}, [], ringkasan, [("Rekap per vaksin", rekap)])


# ------------------------------------------------------------------ pengobatan
def _ui_pengobatan():
    with st.columns(2)[0]:
        s = _pilih("Sapi", "lap_obat_sapi", [(int(x["id_sapi"]), x["kode_sapi"]) for x in _opsi_sapi()], "Semua sapi")
    return {"sapi": s}


def _build_pengobatan(awal, akhir, f) -> Laporan:
    cond, params = ["COALESCE(po.tanggal_pengobatan, pk.tanggal_pemeriksaan) BETWEEN %s AND %s"], [awal, akhir]
    if f["sapi"]: cond.append("pk.id_sapi = %s"); params.append(f["sapi"])
    df = query_df("SELECT COALESCE(po.tanggal_pengobatan, pk.tanggal_pemeriksaan) AS tanggal, s.kode_sapi AS sapi, pk.diagnosis, "
                  "po.nama_obat AS obat, po.dosis, po.keterangan, u.nama_pengguna AS oleh FROM Pengobatan po "
                  "JOIN Pemeriksaan_Kesehatan pk ON pk.id_pemeriksaan = po.id_pemeriksaan JOIN Sapi s ON s.id_sapi = pk.id_sapi "
                  f"JOIN Pengguna u ON u.id_pengguna = pk.id_pengguna WHERE {' AND '.join(cond)} ORDER BY tanggal, po.id_pengobatan", params)
    if df.empty:
        return Laporan("Laporan Pengobatan", pd.DataFrame())
    rekap = df.groupby("obat", as_index=False).size().rename(columns={"obat": "Obat", "size": "Jumlah"})
    out = df.rename(columns={"tanggal": "Tanggal", "sapi": "Sapi", "diagnosis": "Diagnosis", "obat": "Obat", "dosis": "Dosis",
                             "keterangan": "Keterangan", "oleh": "Diperiksa oleh"})
    ringkasan = [("Jumlah pengobatan", str(len(df))), ("Sapi diobati", str(df["sapi"].nunique())), ("Jenis obat", str(df["obat"].nunique()))]
    return Laporan("Laporan Pengobatan", out, {"Tanggal": "tanggal"}, [], ringkasan, [("Rekap per obat", rekap)])


# ------------------------------------------------------------------ daftar laporan per role
LAPORAN = {
    "produksi": ("🥛 Produksi Susu", (ADMIN, PETERNAK), _ui_produksi, _build_produksi),
    "penjualan": ("💰 Penjualan Susu", (ADMIN,), _ui_penjualan, _build_penjualan),
    "pakan": ("🥬 Pemberian Pakan", (ADMIN, PETERNAK), _ui_pakan, _build_pakan),
    "kesehatan": ("🩺 Kesehatan Sapi", (ADMIN, DOKTER), _ui_kesehatan, _build_kesehatan),
    "vaksinasi": ("💉 Vaksinasi", (ADMIN, DOKTER), _ui_vaksinasi, _build_vaksinasi),
    "pengobatan": ("💊 Pengobatan", (ADMIN, DOKTER), _ui_pengobatan, _build_pengobatan),
}


def laporan_tersedia(role: str) -> list:
    return [k for k, (_, roles, _, _) in LAPORAN.items() if role in roles]


def _ekspor(lap: Laporan, key: str, awal, akhir, user):
    st.subheader("📥 Ekspor Laporan")
    periode = f"{format_tanggal(awal)} s/d {format_tanggal(akhir)}"
    nama = f"laporan_{key}_{awal:%Y%m%d}_{akhir:%Y%m%d}"
    c1, c2, c3 = st.columns([2, 2, 3])
    with c3:
        pisah = st.radio("Pemisah kolom CSV", ["Koma ( , )", "Titik koma ( ; )"], horizontal=True, key=f"lap_{key}_pisah",
                         help="Pilih titik koma jika Excel Anda memakai pengaturan regional Indonesia dan CSV terbuka dalam satu kolom.")
    c1.download_button("📊 Unduh Excel (.xlsx)", to_excel_bytes(lap.df, lap.judul, periode, user["nama"], lap.format_kolom, lap.kolom_total),
                       file_name=f"{nama}.xlsx", key=f"lap_{key}_xlsx", type="primary",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    c2.download_button("📄 Unduh CSV (.csv)", to_csv_bytes(lap.df, ";" if "Titik" in pisah else ","),
                       file_name=f"{nama}.csv", mime="text/csv", key=f"lap_{key}_csv")


def render():
    user = current_user()
    st.title("📑 Laporan")
    tersedia = laporan_tersedia(user["role"])
    if not tersedia:
        st.info("Tidak ada laporan yang tersedia untuk role Anda.")
        return
    c1, c2 = st.columns([1, 2])
    key = c1.selectbox("Jenis laporan", tersedia, format_func=lambda k: LAPORAN[k][0], key="lap_jenis")
    with c2:
        rentang = pilih_rentang(f"lap_{key}_rentang", hari=90, label="Periode tanggal")
    _, roles, ui, build = LAPORAN[key]
    if user["role"] not in roles:  # pengaman tambahan
        st.error("🚫 Anda tidak memiliki hak akses ke laporan ini.")
        return
    filters = ui()
    if rentang is None:
        return
    awal, akhir = rentang
    lap = build(awal, akhir, filters)
    st.markdown("---")
    if lap.df.empty:
        st.info("Tidak ada data pada periode dan filter yang dipilih.")
        return
    st.subheader(lap.judul)
    st.caption(f"Periode {format_tanggal(awal)} s/d {format_tanggal(akhir)} · {len(lap.df)} baris")
    kolom = st.columns(len(lap.ringkasan))
    for k, (label, nilai) in zip(kolom, lap.ringkasan):
        k.metric(label, nilai)
    st.dataframe(tampilkan(lap.df, lap.format_kolom), hide_index=True, width="stretch")
    for judul, tabel in lap.tambahan:
        with st.expander(f"📊 {judul}", expanded=True):
            st.dataframe(tabel, hide_index=True, width="stretch")
    _ekspor(lap, key, awal, akhir, user)
