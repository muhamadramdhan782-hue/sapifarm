"""Penjualan Susu (khusus admin): pilih pabrik, volume dan harga per ras, subtotal dan total otomatis, stok berkurang otomatis."""
from datetime import date
from decimal import Decimal

import streamlit as st
from mysql.connector import Error

from auth.auth import current_user, require_role
from database.connection import fetch_one, friendly_db_error, query_df, transaction
from utils.helpers import flash, format_angka, format_rupiah, format_tanggal, pilih_rentang, show_flash
from utils.stok import StokError, desimal, ubah_stok

STATUS = ["lunas", "belum lunas"]


def _ras():
    return query_df("SELECT id_ras, nama_ras, harga_per_liter, volume_susu FROM Ras_Sapi ORDER BY nama_ras").to_dict("records")


def _pabrik():
    return query_df("SELECT id_pabrik, nama_pabrik FROM Pabrik_Pelanggan ORDER BY nama_pabrik").to_dict("records")


def hitung_subtotal(volume, harga) -> Decimal:
    return (desimal(volume) * desimal(harga)).quantize(Decimal("0.01"))


# ---------------------------------------------------------------- simpan (satu transaksi)
def _simpan(id_pabrik, tanggal, status, baris: list, id_pengguna):
    """baris: [(id_ras, volume, harga)]. Stok berkurang otomatis; ditolak bila melebihi stok."""
    total = sum(hitung_subtotal(v, h) for _, v, h in baris)
    with transaction() as cur:
        cur.execute("INSERT INTO Penjualan (id_pabrik, id_pengguna, tanggal_penjualan, total_harga, status_penjualan) "
                    "VALUES (%s, %s, %s, %s, %s)", (id_pabrik, id_pengguna, tanggal, total, status))
        id_penjualan = cur.lastrowid
        for id_ras, v, h in baris:
            ubah_stok(cur, id_ras, -desimal(v))
            cur.execute("INSERT INTO Detail_Penjualan (id_penjualan, id_ras, volume_liter, harga_per_liter, subtotal) "
                        "VALUES (%s, %s, %s, %s, %s)", (id_penjualan, id_ras, desimal(v), desimal(h), hitung_subtotal(v, h)))
    return total


def _batalkan(id_penjualan):
    with transaction() as cur:
        cur.execute("SELECT id_ras, volume_liter FROM Detail_Penjualan WHERE id_penjualan = %s", (id_penjualan,))
        for d in cur.fetchall():
            ubah_stok(cur, d["id_ras"], d["volume_liter"])  # stok dikembalikan
        cur.execute("DELETE FROM Detail_Penjualan WHERE id_penjualan = %s", (id_penjualan,))
        cur.execute("DELETE FROM Penjualan WHERE id_penjualan = %s", (id_penjualan,))


def _rincian(id_penjualan):
    return query_df("SELECT r.nama_ras AS Ras, d.volume_liter, d.harga_per_liter, d.subtotal "
                    "FROM Detail_Penjualan d JOIN Ras_Sapi r ON r.id_ras = d.id_ras WHERE d.id_penjualan = %s "
                    "ORDER BY r.nama_ras", (id_penjualan,))


def _tampil_rincian(df):
    if df.empty:
        st.info("Tidak ada rincian.")
        return
    t = df.assign(**{"Volume": df["volume_liter"].map(lambda v: f"{format_angka(v)} L"),
                     "Harga/Liter": df["harga_per_liter"].map(format_rupiah),
                     "Subtotal": df["subtotal"].map(format_rupiah)})[["Ras", "Volume", "Harga/Liter", "Subtotal"]]
    st.dataframe(t, hide_index=True, width="stretch")
    st.markdown(f"**Total: {format_rupiah(df['subtotal'].sum())}**")


# ---------------------------------------------------------------- tab
def _tab_riwayat():
    rentang = pilih_rentang("jual_rentang")
    pabrik = _pabrik()
    c1, c2 = st.columns(2)
    f_pabrik = c1.selectbox("Pabrik", [None] + [int(p["id_pabrik"]) for p in pabrik], key="jual_f_pabrik",
                            format_func=lambda i: "Semua pabrik" if i is None else next(p["nama_pabrik"] for p in pabrik if int(p["id_pabrik"]) == i))
    f_status = c2.selectbox("Status", [None] + STATUS, key="jual_f_status",
                            format_func=lambda s: "Semua status" if s is None else s.capitalize())
    if rentang is None:
        return
    cond, params = ["pj.tanggal_penjualan BETWEEN %s AND %s"], [rentang[0], rentang[1]]
    if f_pabrik:
        cond.append("pj.id_pabrik = %s"); params.append(f_pabrik)
    if f_status:
        cond.append("pj.status_penjualan = %s"); params.append(f_status)
    df = query_df(
        "SELECT pj.id_penjualan, pj.tanggal_penjualan, pf.nama_pabrik, pj.total_harga, pj.status_penjualan, u.nama_pengguna "
        "FROM Penjualan pj JOIN Pabrik_Pelanggan pf ON pf.id_pabrik = pj.id_pabrik "
        "JOIN Pengguna u ON u.id_pengguna = pj.id_pengguna "
        f"WHERE {' AND '.join(cond)} ORDER BY pj.tanggal_penjualan DESC, pj.id_penjualan DESC", params)
    if df.empty:
        st.info("Belum ada transaksi penjualan pada filter ini.")
        return
    m = st.columns(3)
    m[0].metric("Jumlah transaksi", len(df))
    m[1].metric("Total penjualan", format_rupiah(df["total_harga"].sum()))
    m[2].metric("Belum lunas", format_rupiah(df.loc[df["status_penjualan"] == "belum lunas", "total_harga"].sum()))
    st.dataframe(df.assign(
        Tanggal=df["tanggal_penjualan"].map(format_tanggal), Total=df["total_harga"].map(format_rupiah),
        Status=df["status_penjualan"].str.capitalize(),
    )[["id_penjualan", "Tanggal", "nama_pabrik", "Total", "Status", "nama_pengguna"]].rename(
        columns={"id_penjualan": "ID", "nama_pabrik": "Pabrik", "nama_pengguna": "Dicatat oleh"}),
        hide_index=True, width="stretch")
    pilih = st.selectbox("Lihat rincian transaksi", df["id_penjualan"].astype(int).tolist(), key="jual_lihat",
                         format_func=lambda i: f"#{i}")
    _tampil_rincian(_rincian(pilih))


def _tab_catat():
    ras, pabrik = _ras(), _pabrik()
    if not pabrik:
        st.warning("Belum ada pabrik pelanggan. Tambahkan dulu di menu Pabrik Pelanggan.")
        return
    n = st.session_state.get("jual_add_n", 0)
    st.caption("Subtotal dan total dihitung otomatis. Stok susu berkurang otomatis setelah transaksi disimpan.")
    p_ids = [int(p["id_pabrik"]) for p in pabrik]
    c1, c2, c3 = st.columns(3)
    id_pabrik = c1.selectbox("Pabrik Pelanggan *", p_ids, index=None, placeholder="Pilih pabrik...", key=f"jual_{n}_pabrik",
                             format_func=lambda i: next(p["nama_pabrik"] for p in pabrik if int(p["id_pabrik"]) == i))
    tanggal = c2.date_input("Tanggal Penjualan *", value=date.today(), max_value=date.today(), key=f"jual_{n}_tgl", format="DD-MM-YYYY")
    status = c3.selectbox("Status Pembayaran *", STATUS, index=1, format_func=str.capitalize, key=f"jual_{n}_status")

    st.markdown("**Susu yang dijual**")
    baris, total = [], Decimal("0")
    for r in ras:
        stok = float(r["volume_susu"])
        kunci_vol = f"jual_{n}_vol_{r['id_ras']}"
        if st.session_state.get(kunci_vol, 0.0) > max(stok, 0.0):  # stok berubah saat form terbuka
            st.session_state[kunci_vol] = max(stok, 0.0)
        a, b, c = st.columns([2, 2, 2])
        a.markdown(f"**{r['nama_ras']}**  \nStok: {format_angka(stok)} L")
        vol = b.number_input("Volume (liter)", min_value=0.0, max_value=max(stok, 0.0), value=0.0, step=0.5, format="%.2f",
                             disabled=stok <= 0, key=kunci_vol)
        harga = c.number_input("Harga per liter (Rp)", min_value=0.0, max_value=100000000.0, step=100.0, format="%.2f",
                               value=float(r["harga_per_liter"] or 0), key=f"jual_{n}_harga_{r['id_ras']}")
        if vol > 0:
            sub = hitung_subtotal(vol, harga)
            total += sub
            baris.append((int(r["id_ras"]), vol, harga))
            st.caption(f"Subtotal {r['nama_ras']}: {format_rupiah(sub)}")
    st.metric("Total Harga Penjualan", format_rupiah(total))

    if st.button("💾 Simpan Penjualan", type="primary", key=f"jual_{n}_simpan"):
        errors = []
        if id_pabrik is None:
            errors.append("Pabrik pelanggan wajib dipilih.")
        if not baris:
            errors.append("Isi volume susu minimal pada satu ras.")
        if any(h <= 0 for _, _, h in baris):
            errors.append("Harga per liter harus lebih dari 0.")
        if errors:
            for e in errors:
                st.error(e)
            return
        try:
            total_simpan = _simpan(id_pabrik, tanggal, status, baris, current_user()["id"])
        except (Error, StokError) as e:
            st.error(str(e) if isinstance(e, StokError) else friendly_db_error(e))
            return
        st.session_state["jual_add_n"] = n + 1
        flash(f"Penjualan berhasil dicatat. Total {format_rupiah(total_simpan)}; stok susu berkurang otomatis.")
        st.rerun()


def _pilih(key):
    df = query_df("SELECT pj.id_penjualan, pj.tanggal_penjualan, pf.nama_pabrik FROM Penjualan pj "
                  "JOIN Pabrik_Pelanggan pf ON pf.id_pabrik = pj.id_pabrik "
                  "ORDER BY pj.tanggal_penjualan DESC, pj.id_penjualan DESC LIMIT 200")
    if df.empty:
        st.info("Belum ada transaksi penjualan.")
        return None
    rows = {int(r["id_penjualan"]): r for r in df.to_dict("records")}
    return st.selectbox("Pilih transaksi", list(rows), key=key, format_func=lambda i:
                        f"#{i} · {format_tanggal(rows[i]['tanggal_penjualan'])} · {rows[i]['nama_pabrik']}")


def _tab_ubah():
    st.caption("Anda dapat mengubah pabrik, tanggal, dan status pembayaran. Untuk mengubah volume atau harga, "
               "batalkan transaksi lalu catat ulang agar stok tetap akurat.")
    rid = _pilih("jual_edit_pick")
    if rid is None:
        return
    rec = fetch_one("SELECT * FROM Penjualan WHERE id_penjualan = %s", (rid,))
    if rec is None:
        st.warning("Transaksi tidak ditemukan.")
        return
    pabrik = _pabrik()
    p_ids = [int(p["id_pabrik"]) for p in pabrik]
    with st.form(f"jual_form_edit_{rid}"):
        id_pabrik = st.selectbox("Pabrik Pelanggan *", p_ids, index=p_ids.index(rec["id_pabrik"]) if rec["id_pabrik"] in p_ids else None,
                                 format_func=lambda i: next(p["nama_pabrik"] for p in pabrik if int(p["id_pabrik"]) == i), key=f"jual_e_{rid}_pabrik")
        tanggal = st.date_input("Tanggal Penjualan *", value=rec["tanggal_penjualan"], max_value=date.today(),
                                key=f"jual_e_{rid}_tgl", format="DD-MM-YYYY")
        opsi = STATUS + ([rec["status_penjualan"]] if rec["status_penjualan"] not in STATUS else [])
        status = st.selectbox("Status Pembayaran *", opsi, index=opsi.index(rec["status_penjualan"]),
                              format_func=str.capitalize, key=f"jual_e_{rid}_status")
        kirim = st.form_submit_button("💾 Simpan Perubahan", type="primary")
    st.markdown("**Rincian (tidak dapat diubah)**")
    _tampil_rincian(_rincian(rid))
    if not kirim:
        return
    if id_pabrik is None:
        st.error("Pabrik pelanggan wajib dipilih.")
        return
    try:
        with transaction() as cur:
            cur.execute("UPDATE Penjualan SET id_pabrik=%s, tanggal_penjualan=%s, status_penjualan=%s WHERE id_penjualan=%s",
                        (id_pabrik, tanggal, status, rid))
    except Error as e:
        st.error(friendly_db_error(e))
        return
    flash("Data penjualan berhasil diperbarui.")
    st.rerun()


def _tab_hapus():
    rid = _pilih("jual_del_pick")
    if rid is None:
        return
    st.warning(f"Membatalkan transaksi **#{rid}** akan menghapusnya dan **mengembalikan** volume susu ke stok. "
               "Tindakan ini tidak dapat dibatalkan.")
    _tampil_rincian(_rincian(rid))
    yakin = st.checkbox("Saya yakin ingin membatalkan transaksi ini", key=f"jual_del_yakin_{rid}")
    if st.button("🗑️ Batalkan Transaksi", type="primary", disabled=not yakin, key=f"jual_del_btn_{rid}"):
        try:
            _batalkan(rid)
        except (Error, StokError) as e:
            st.error(str(e) if isinstance(e, StokError) else friendly_db_error(e))
            return
        flash("Transaksi penjualan dibatalkan dan stok susu dikembalikan.")
        st.rerun()


def render():
    require_role("admin")
    st.title("💰 Penjualan Susu")
    show_flash()
    tabs = st.tabs(["📋 Riwayat", "➕ Catat Penjualan", "✏️ Ubah", "🗑️ Batalkan"])
    with tabs[0]: _tab_riwayat()
    with tabs[1]: _tab_catat()
    with tabs[2]: _tab_ubah()
    with tabs[3]: _tab_hapus()
