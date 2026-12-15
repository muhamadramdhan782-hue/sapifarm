"""Produksi Susu: catat produksi per sesi dan per ras (stok susu bertambah otomatis), riwayat, dan laporan."""
from datetime import date

import pandas as pd
import streamlit as st
from mysql.connector import Error

from auth.auth import current_user, require_role
from database.connection import fetch_all, fetch_one, friendly_db_error, query_df, transaction
from utils.helpers import flash, format_angka, format_tanggal, pilih_rentang, show_flash
from utils.stok import StokError, desimal, ubah_stok

SESI = ["pagi", "sore"]
WARNA = ["#2E7D32", "#8D6E63", "#66BB6A", "#A1887F", "#1B5E20", "#BCAAA4"]


def _ras():
    return query_df("SELECT id_ras, nama_ras, volume_susu FROM Ras_Sapi ORDER BY nama_ras").to_dict("records")


def _detail(id_produksi) -> dict:
    rows = fetch_all("SELECT id_detail_produksi, id_ras, volume_susu FROM Detail_Produksi_Susu WHERE id_produksi = %s",
                     (id_produksi,))
    return {r["id_ras"]: (r["id_detail_produksi"], r["volume_susu"]) for r in rows}


# ---------------------------------------------------------------- form
def _form(prefix, ras, header=None, volumes=None, label_tombol="💾 Simpan"):
    volumes = volumes or {}
    sesi_opsi = list(SESI)
    if header and header["sesi"] not in sesi_opsi:
        sesi_opsi.append(header["sesi"])
    with st.form(f"form_{prefix}"):
        tanggal = st.date_input("Tanggal Produksi *", value=header["tanggal_produksi"] if header else date.today(),
                                max_value=date.today(), key=f"{prefix}_tgl", format="DD-MM-YYYY")
        sesi = st.selectbox("Sesi Pemerahan *", sesi_opsi, format_func=str.capitalize, key=f"{prefix}_sesi",
                            index=sesi_opsi.index(header["sesi"]) if header else 0)
        st.markdown("**Volume susu per ras (liter)** — isi 0 jika ras tidak diperah pada sesi ini")
        kolom = st.columns(min(3, max(1, len(ras))))
        vol = {}
        for i, r in enumerate(ras):
            with kolom[i % len(kolom)]:
                vol[int(r["id_ras"])] = st.number_input(
                    r["nama_ras"], min_value=0.0, max_value=1000000.0, step=0.5, format="%.2f",
                    value=float(volumes.get(int(r["id_ras"]), 0)), key=f"{prefix}_ras_{r['id_ras']}")
        kirim = st.form_submit_button(label_tombol, type="primary")
    return tanggal, sesi, vol, kirim


def _validasi(tanggal, sesi, vol, id_produksi=None) -> list:
    errors = []
    if sum(vol.values()) <= 0:
        errors.append("Isi volume susu minimal pada satu ras (total harus lebih dari 0).")
    if tanggal > date.today():
        errors.append("Tanggal tidak boleh di masa depan.")
    ada = fetch_one("SELECT COUNT(*) AS n FROM Produksi_Susu WHERE tanggal_produksi = %s AND sesi = %s "
                    "AND id_produksi <> %s", (tanggal, sesi, id_produksi or 0))["n"]
    if ada:
        errors.append(f"Produksi sesi {sesi} tanggal {format_tanggal(tanggal)} sudah tercatat. "
                      "Gunakan tab Ubah untuk mengoreksinya.")
    return errors


# ---------------------------------------------------------------- simpan (satu transaksi)
def _simpan_baru(tanggal, sesi, vol, id_pengguna):
    with transaction() as cur:
        cur.execute("INSERT INTO Produksi_Susu (id_pengguna, tanggal_produksi, sesi) VALUES (%s, %s, %s)",
                    (id_pengguna, tanggal, sesi))
        id_produksi = cur.lastrowid
        for id_ras, v in vol.items():
            if v > 0:
                cur.execute("INSERT INTO Detail_Produksi_Susu (id_produksi, id_ras, volume_susu) VALUES (%s, %s, %s)",
                            (id_produksi, id_ras, desimal(v)))
                ubah_stok(cur, id_ras, desimal(v))


def _simpan_ubah(id_produksi, tanggal, sesi, vol):
    lama = _detail(id_produksi)
    with transaction() as cur:
        cur.execute("UPDATE Produksi_Susu SET tanggal_produksi = %s, sesi = %s WHERE id_produksi = %s",
                    (tanggal, sesi, id_produksi))
        for id_ras, v in vol.items():
            baru = desimal(v)
            id_detail, awal = lama.get(id_ras, (None, 0))
            if baru == awal:
                continue
            if id_detail is None:
                cur.execute("INSERT INTO Detail_Produksi_Susu (id_produksi, id_ras, volume_susu) VALUES (%s, %s, %s)",
                            (id_produksi, id_ras, baru))
            elif baru == 0:
                cur.execute("DELETE FROM Detail_Produksi_Susu WHERE id_detail_produksi = %s", (id_detail,))
            else:
                cur.execute("UPDATE Detail_Produksi_Susu SET volume_susu = %s WHERE id_detail_produksi = %s",
                            (baru, id_detail))
            ubah_stok(cur, id_ras, baru - awal)


def _hapus(id_produksi):
    with transaction() as cur:
        cur.execute("SELECT id_ras, volume_susu FROM Detail_Produksi_Susu WHERE id_produksi = %s", (id_produksi,))
        for d in cur.fetchall():
            ubah_stok(cur, d["id_ras"], -d["volume_susu"])
        cur.execute("DELETE FROM Detail_Produksi_Susu WHERE id_produksi = %s", (id_produksi,))
        cur.execute("DELETE FROM Produksi_Susu WHERE id_produksi = %s", (id_produksi,))


# ---------------------------------------------------------------- tab
def _tab_riwayat():
    rentang = pilih_rentang("produksi_rentang")
    if rentang is None:
        return
    head = query_df(
        "SELECT p.id_produksi, p.tanggal_produksi, p.sesi, u.nama_pengguna, COALESCE(SUM(d.volume_susu), 0) AS total "
        "FROM Produksi_Susu p JOIN Pengguna u ON u.id_pengguna = p.id_pengguna "
        "LEFT JOIN Detail_Produksi_Susu d ON d.id_produksi = p.id_produksi "
        "WHERE p.tanggal_produksi BETWEEN %s AND %s "
        "GROUP BY p.id_produksi, p.tanggal_produksi, p.sesi, u.nama_pengguna "
        "ORDER BY p.tanggal_produksi DESC, p.id_produksi DESC", (rentang[0], rentang[1]))
    if head.empty:
        st.info("Belum ada data produksi pada periode ini.")
    else:
        det = query_df(
            "SELECT d.id_produksi, r.nama_ras, d.volume_susu FROM Detail_Produksi_Susu d "
            "JOIN Ras_Sapi r ON r.id_ras = d.id_ras JOIN Produksi_Susu p ON p.id_produksi = d.id_produksi "
            "WHERE p.tanggal_produksi BETWEEN %s AND %s ORDER BY r.nama_ras", (rentang[0], rentang[1]))
        rincian = det.groupby("id_produksi").apply(
            lambda g: ", ".join(f"{n} {format_angka(v)} L" for n, v in zip(g["nama_ras"], g["volume_susu"])),
            include_groups=False)
        head["Rincian"] = head["id_produksi"].map(rincian).fillna("-")
        m = st.columns(4)
        m[0].metric("Total produksi", f"{format_angka(head['total'].sum())} L")
        m[1].metric("Jumlah sesi", len(head))
        m[2].metric("Rata-rata per sesi", f"{format_angka(head['total'].mean())} L")
        pagi = head.loc[head["sesi"] == "pagi", "total"].sum()
        m[3].metric("Pagi / Sore", f"{format_angka(pagi, 0)} / {format_angka(head['total'].sum() - pagi, 0)} L")
        tampil = head.assign(
            Tanggal=head["tanggal_produksi"].map(format_tanggal), Sesi=head["sesi"].str.capitalize(),
            Total=head["total"].map(lambda v: f"{format_angka(v)} L"),
        )[["id_produksi", "Tanggal", "Sesi", "Rincian", "Total", "nama_pengguna"]].rename(
            columns={"id_produksi": "ID", "nama_pengguna": "Dicatat oleh"})
        st.dataframe(tampil, hide_index=True, width="stretch")

    with st.expander("🔎 Cek konsistensi stok (tercatat vs hitungan)"):
        cek = query_df(
            "SELECT r.nama_ras, r.volume_susu AS tercatat, COALESCE(p.total, 0) - COALESCE(j.total, 0) AS hitung "
            "FROM Ras_Sapi r "
            "LEFT JOIN (SELECT id_ras, SUM(volume_susu) AS total FROM Detail_Produksi_Susu GROUP BY id_ras) p ON p.id_ras = r.id_ras "
            "LEFT JOIN (SELECT id_ras, SUM(volume_liter) AS total FROM Detail_Penjualan GROUP BY id_ras) j ON j.id_ras = r.id_ras "
            "ORDER BY r.nama_ras")
        if not cek.empty:
            cek["Status"] = ["✅ Sesuai" if abs(a - b) < 0.005 else "⚠️ Selisih" for a, b in zip(cek["tercatat"], cek["hitung"])]
            cek["tercatat"] = cek["tercatat"].map(format_angka)
            cek["hitung"] = cek["hitung"].map(format_angka)
            st.dataframe(cek.rename(columns={"nama_ras": "Ras", "tercatat": "Stok tercatat (L)", "hitung": "Produksi − Penjualan (L)"}),
                         hide_index=True, width="stretch")
            st.caption("Stok tercatat harus sama dengan total produksi dikurangi total penjualan.")


def _tab_catat():
    ras = _ras()
    if not ras:
        st.warning("Belum ada data ras sapi. Tambahkan ras terlebih dahulu (menu Ras Sapi, khusus admin).")
        return
    n = st.session_state.get("produksi_add_n", 0)
    st.caption("Stok susu tiap ras bertambah otomatis sesuai volume yang dicatat.")
    tanggal, sesi, vol, kirim = _form(f"produksi_add_{n}", ras, label_tombol="💾 Simpan Produksi")
    if not kirim:
        return
    errors = _validasi(tanggal, sesi, vol)
    if errors:
        for e in errors:
            st.error(e)
        return
    try:
        _simpan_baru(tanggal, sesi, vol, current_user()["id"])
    except (Error, StokError) as e:
        st.error(str(e) if isinstance(e, StokError) else friendly_db_error(e))
        return
    st.session_state["produksi_add_n"] = n + 1
    flash(f"Produksi berhasil dicatat. Total {format_angka(sum(vol.values()))} liter ditambahkan ke stok.")
    st.rerun()


def _pilih(key, milik_sendiri):
    me = current_user()
    sql = ("SELECT p.id_produksi, p.tanggal_produksi, p.sesi FROM Produksi_Susu p ")
    params = ()
    if milik_sendiri:
        sql += "WHERE p.id_pengguna = %s "
        params = (me["id"],)
    df = query_df(sql + "ORDER BY p.tanggal_produksi DESC, p.id_produksi DESC LIMIT 200", params)
    if df.empty:
        st.info("Belum ada catatan produksi yang dapat dipilih.")
        return None
    rows = {int(r["id_produksi"]): r for r in df.to_dict("records")}
    return st.selectbox("Pilih catatan produksi", list(rows), key=key, format_func=lambda i:
                        f"#{i} · {format_tanggal(rows[i]['tanggal_produksi'])} · sesi {rows[i]['sesi']}")


def _tab_ubah():
    me = current_user()
    if me["role"] != "admin":
        st.caption("Anda hanya dapat mengubah catatan yang Anda buat sendiri.")
    rid = _pilih("produksi_edit_pick", me["role"] != "admin")
    if rid is None:
        return
    header = fetch_one("SELECT * FROM Produksi_Susu WHERE id_produksi = %s", (rid,))
    if header is None or (me["role"] != "admin" and header["id_pengguna"] != me["id"]):
        st.warning("Catatan tidak ditemukan atau bukan milik Anda.")
        return
    lama = {k: float(v[1]) for k, v in _detail(rid).items()}
    tanggal, sesi, vol, kirim = _form(f"produksi_edit_{rid}", _ras(), header, lama, "💾 Simpan Perubahan")
    if not kirim:
        return
    errors = _validasi(tanggal, sesi, vol, rid)
    if errors:
        for e in errors:
            st.error(e)
        return
    try:
        _simpan_ubah(rid, tanggal, sesi, vol)
    except (Error, StokError) as e:
        st.error(str(e) if isinstance(e, StokError) else friendly_db_error(e))
        return
    flash("Catatan produksi berhasil diperbarui dan stok disesuaikan.")
    st.rerun()


def _tab_hapus():
    rid = _pilih("produksi_del_pick", False)
    if rid is None:
        return
    st.warning(f"Menghapus catatan produksi **#{rid}** akan mengurangi stok susu sebesar volume yang tercatat. "
               "Tindakan ini tidak dapat dibatalkan.")
    yakin = st.checkbox("Saya yakin ingin menghapus catatan ini", key=f"produksi_del_yakin_{rid}")
    if st.button("🗑️ Hapus Produksi", type="primary", disabled=not yakin, key=f"produksi_del_btn_{rid}"):
        try:
            _hapus(rid)
        except (Error, StokError) as e:
            st.error(str(e) if isinstance(e, StokError) else friendly_db_error(e))
            return
        flash("Catatan produksi berhasil dihapus dan stok disesuaikan.")
        st.rerun()


BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September",
         "Oktober", "November", "Desember"]


def laporan_produksi(df: pd.DataFrame, jenis: str) -> pd.DataFrame:
    """Rekap volume per periode (Harian/Mingguan/Bulanan) dan per ras. df: tanggal, ras, volume."""
    d = df.copy()
    d["tanggal"] = pd.to_datetime(d["tanggal"])
    if jenis == "Harian":
        d["periode"] = d["tanggal"].dt.strftime("%Y-%m-%d")
    elif jenis == "Mingguan":
        awal = d["tanggal"] - pd.to_timedelta(d["tanggal"].dt.weekday, unit="D")
        d["periode"] = awal.dt.strftime("%Y-%m-%d") + " s/d " + (awal + pd.Timedelta(days=6)).dt.strftime("%Y-%m-%d")
    else:
        d["periode"] = d["tanggal"].dt.strftime("%Y-%m")
    pivot = d.pivot_table(index="periode", columns="ras", values="volume", aggfunc="sum", fill_value=0).sort_index()
    pivot["Total"] = pivot.sum(axis=1)
    return pivot


def _tab_laporan():
    c1, c2 = st.columns([1, 2])
    jenis = c1.radio("Jenis laporan", ["Harian", "Mingguan", "Bulanan"], horizontal=True, key="produksi_lap_jenis")
    with c2:
        rentang = pilih_rentang("produksi_lap_rentang", hari=90)
    if rentang is None:
        return
    df = query_df(
        "SELECT p.tanggal_produksi AS tanggal, r.nama_ras AS ras, d.volume_susu AS volume FROM Produksi_Susu p "
        "JOIN Detail_Produksi_Susu d ON d.id_produksi = p.id_produksi JOIN Ras_Sapi r ON r.id_ras = d.id_ras "
        "WHERE p.tanggal_produksi BETWEEN %s AND %s", (rentang[0], rentang[1]))
    if df.empty:
        st.info("Tidak ada data produksi pada periode ini.")
        return
    pivot = laporan_produksi(df, jenis)
    m = st.columns(3)
    m[0].metric("Total produksi", f"{format_angka(pivot['Total'].sum())} L")
    m[1].metric(f"Jumlah periode ({jenis.lower()})", len(pivot))
    m[2].metric("Rata-rata per periode", f"{format_angka(pivot['Total'].mean())} L")
    st.bar_chart(pivot.drop(columns="Total"), color=WARNA[: len(pivot.columns) - 1], height=280)
    tampil = pivot.copy()
    tampil.loc["TOTAL"] = tampil.sum()
    st.dataframe(tampil.map(lambda v: format_angka(v)).rename_axis("Periode").reset_index(), hide_index=True, width="stretch")


def render():
    require_role("admin", "peternak")
    me = current_user()
    st.title("🥛 Produksi Susu")
    show_flash()
    if me["role"] == "admin":
        tabs = st.tabs(["📋 Riwayat", "➕ Catat Produksi", "✏️ Ubah", "🗑️ Hapus", "📈 Laporan"])
        with tabs[0]: _tab_riwayat()
        with tabs[1]: _tab_catat()
        with tabs[2]: _tab_ubah()
        with tabs[3]: _tab_hapus()
        with tabs[4]: _tab_laporan()
    else:
        tabs = st.tabs(["📋 Riwayat", "➕ Catat Produksi", "✏️ Ubah", "📈 Laporan"])
        with tabs[0]: _tab_riwayat()
        with tabs[1]: _tab_catat()
        with tabs[2]: _tab_ubah()
        with tabs[3]: _tab_laporan()
