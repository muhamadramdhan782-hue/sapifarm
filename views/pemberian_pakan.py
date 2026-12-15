"""Pemberian Pakan: catat, ubah, hapus, dan riwayat pemberian pakan per kandang."""
from datetime import date

import streamlit as st
from mysql.connector import Error

from auth.auth import current_user, require_role
from database.connection import execute, fetch_one, friendly_db_error, query_df
from utils.helpers import flash, format_angka, format_tanggal, pilih_rentang, show_flash

WAKTU = ["Pagi", "Siang", "Sore"]


def _master():
    kandang = query_df("SELECT id_kandang, nama_kandang FROM Kandang ORDER BY nama_kandang").to_dict("records")
    pakan = query_df("SELECT id_pakan, nama_pakan, satuan FROM Jenis_Pakan ORDER BY nama_pakan").to_dict("records")
    users = query_df("SELECT id_pengguna, nama_pengguna FROM Pengguna ORDER BY nama_pengguna").to_dict("records")
    return kandang, pakan, users


def _idx(ids, nilai):
    return ids.index(nilai) if nilai in ids else None


def _form(prefix, record, label_tombol):
    """Form pemberian pakan. Mengembalikan (nilai, tombol_ditekan)."""
    me = current_user()
    admin = me["role"] == "admin"
    kandang, pakan, users = _master()
    k_ids = [int(k["id_kandang"]) for k in kandang]
    p_ids = [int(p["id_pakan"]) for p in pakan]
    u_ids = [int(u["id_pengguna"]) for u in users]
    k_lbl = {int(k["id_kandang"]): k["nama_kandang"] for k in kandang}
    p_lbl = {int(p["id_pakan"]): f"{p['nama_pakan']} ({p['satuan'] or '-'})" for p in pakan}
    u_lbl = {int(u["id_pengguna"]): u["nama_pengguna"] for u in users}
    waktu = list(WAKTU)
    if record and record["keterangan"] and record["keterangan"] not in waktu:
        waktu.append(record["keterangan"])

    with st.form(f"form_{prefix}"):
        tanggal = st.date_input("Tanggal Pemberian *", value=record["tanggal"] if record else date.today(),
                                max_value=date.today(), key=f"{prefix}_tgl", format="DD-MM-YYYY")
        id_kandang = st.selectbox("Kandang *", k_ids, index=_idx(k_ids, record["id_kandang"]) if record else None,
                                  format_func=lambda i: k_lbl[i], placeholder="Pilih kandang...", key=f"{prefix}_kandang")
        id_pakan = st.selectbox("Jenis Pakan *", p_ids, index=_idx(p_ids, record["id_pakan"]) if record else None,
                                format_func=lambda i: p_lbl[i], placeholder="Pilih jenis pakan...", key=f"{prefix}_pakan")
        jumlah = st.number_input("Jumlah Pakan *", min_value=0.0, max_value=1000000.0, step=0.5, format="%.2f",
                                 value=float(record["jumlah"]) if record and record["jumlah"] is not None else None,
                                 key=f"{prefix}_jumlah")
        ket = st.selectbox("Waktu Pemberian *", waktu, index=_idx(waktu, record["keterangan"]) if record else 0,
                           key=f"{prefix}_waktu")
        if admin:
            pj_default = record["id_pengguna"] if record else me["id"]
            pj = st.selectbox("Penanggung Jawab *", u_ids, index=_idx(u_ids, pj_default),
                              format_func=lambda i: u_lbl[i], key=f"{prefix}_pj")
        else:
            pj = record["id_pengguna"] if record else me["id"]
            st.caption(f"Penanggung jawab: **{u_lbl.get(pj, me['nama'])}**")
        kirim = st.form_submit_button(label_tombol, type="primary")
    return {"tanggal": tanggal, "id_kandang": id_kandang, "id_pakan": id_pakan, "jumlah": jumlah,
            "keterangan": ket, "id_pengguna": pj}, kirim


def _validasi(v) -> list:
    errors = []
    if v["id_kandang"] is None:
        errors.append("Kandang wajib dipilih.")
    if v["id_pakan"] is None:
        errors.append("Jenis pakan wajib dipilih.")
    if v["jumlah"] is None or v["jumlah"] <= 0:
        errors.append("Jumlah pakan harus lebih dari 0.")
    if v["tanggal"] > date.today():
        errors.append("Tanggal tidak boleh di masa depan.")
    return errors


def _tab_riwayat():
    rentang = pilih_rentang("pakan_rentang")
    kandang, pakan, _ = _master()
    c1, c2 = st.columns(2)
    f_kandang = c1.selectbox("Kandang", [None] + [int(k["id_kandang"]) for k in kandang], key="pakan_f_kandang",
                             format_func=lambda i: "Semua kandang" if i is None else next(k["nama_kandang"] for k in kandang if int(k["id_kandang"]) == i))
    f_pakan = c2.selectbox("Jenis Pakan", [None] + [int(p["id_pakan"]) for p in pakan], key="pakan_f_pakan",
                           format_func=lambda i: "Semua jenis" if i is None else next(p["nama_pakan"] for p in pakan if int(p["id_pakan"]) == i))
    if rentang is None:
        return
    cond, params = ["pp.tanggal BETWEEN %s AND %s"], [rentang[0], rentang[1]]
    if f_kandang:
        cond.append("pp.id_kandang = %s"); params.append(f_kandang)
    if f_pakan:
        cond.append("pp.id_pakan = %s"); params.append(f_pakan)
    df = query_df(
        "SELECT pp.id_pemberian, pp.tanggal, k.nama_kandang, jp.nama_pakan, jp.satuan, pp.jumlah, "
        "pp.keterangan, u.nama_pengguna "
        "FROM Pemberian_Pakan pp JOIN Kandang k ON k.id_kandang = pp.id_kandang "
        "JOIN Jenis_Pakan jp ON jp.id_pakan = pp.id_pakan JOIN Pengguna u ON u.id_pengguna = pp.id_pengguna "
        f"WHERE {' AND '.join(cond)} ORDER BY pp.tanggal DESC, pp.id_pemberian DESC", params)
    if df.empty:
        st.info("Belum ada catatan pemberian pakan pada filter ini.")
        return
    m1, m2 = st.columns(2)
    m1.metric("Jumlah catatan", len(df))
    total = df.groupby(["nama_pakan", "satuan"], as_index=False)["jumlah"].sum()
    m2.metric("Jenis pakan terpakai", len(total))
    tampil = df.assign(
        Tanggal=df["tanggal"].map(format_tanggal),
        Jumlah=[f"{format_angka(j)} {s or ''}".strip() for j, s in zip(df["jumlah"], df["satuan"])],
    )[["id_pemberian", "Tanggal", "nama_kandang", "nama_pakan", "Jumlah", "keterangan", "nama_pengguna"]].rename(columns={
        "id_pemberian": "ID", "nama_kandang": "Kandang", "nama_pakan": "Pakan",
        "keterangan": "Waktu", "nama_pengguna": "Dicatat oleh"})
    st.dataframe(tampil, hide_index=True, width="stretch")
    st.markdown("**Total pakan per jenis (sesuai filter)**")
    total["Total"] = [f"{format_angka(j)} {s or ''}".strip() for j, s in zip(total["jumlah"], total["satuan"])]
    st.dataframe(total[["nama_pakan", "Total"]].rename(columns={"nama_pakan": "Pakan"}), hide_index=True, width="stretch")


def _tab_catat():
    n = st.session_state.get("pakan_add_n", 0)
    st.caption("Kolom bertanda * wajib diisi.")
    v, kirim = _form(f"pakan_add_{n}", None, "💾 Simpan Catatan Pakan")
    if not kirim:
        return
    errors = _validasi(v)
    if errors:
        for e in errors:
            st.error(e)
        return
    try:
        execute("INSERT INTO Pemberian_Pakan (id_kandang, id_pakan, id_pengguna, tanggal, jumlah, keterangan) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (v["id_kandang"], v["id_pakan"], v["id_pengguna"], v["tanggal"], v["jumlah"], v["keterangan"]))
    except Error as e:
        st.error(friendly_db_error(e))
        return
    st.session_state["pakan_add_n"] = n + 1
    flash("Catatan pemberian pakan berhasil ditambahkan.")
    st.rerun()


def _pilih(key, hanya_milik_sendiri):
    me = current_user()
    sql = ("SELECT pp.id_pemberian, pp.tanggal, k.nama_kandang, jp.nama_pakan FROM Pemberian_Pakan pp "
           "JOIN Kandang k ON k.id_kandang = pp.id_kandang JOIN Jenis_Pakan jp ON jp.id_pakan = pp.id_pakan ")
    params = ()
    if hanya_milik_sendiri:
        sql += "WHERE pp.id_pengguna = %s "
        params = (me["id"],)
    df = query_df(sql + "ORDER BY pp.tanggal DESC, pp.id_pemberian DESC LIMIT 200", params)
    if df.empty:
        st.info("Belum ada catatan yang dapat dipilih.")
        return None
    rows = {int(r["id_pemberian"]): r for r in df.to_dict("records")}
    return st.selectbox("Pilih catatan", list(rows), key=key, format_func=lambda i:
                        f"#{i} · {format_tanggal(rows[i]['tanggal'])} · {rows[i]['nama_kandang']} · {rows[i]['nama_pakan']}")


def _tab_ubah():
    me = current_user()
    if me["role"] != "admin":
        st.caption("Anda hanya dapat mengubah catatan yang Anda buat sendiri.")
    rid = _pilih("pakan_edit_pick", me["role"] != "admin")
    if rid is None:
        return
    record = fetch_one("SELECT * FROM Pemberian_Pakan WHERE id_pemberian = %s", (rid,))
    if record is None or (me["role"] != "admin" and record["id_pengguna"] != me["id"]):
        st.warning("Catatan tidak ditemukan atau bukan milik Anda.")
        return
    v, kirim = _form(f"pakan_edit_{rid}", record, "💾 Simpan Perubahan")
    if not kirim:
        return
    errors = _validasi(v)
    if errors:
        for e in errors:
            st.error(e)
        return
    try:
        execute("UPDATE Pemberian_Pakan SET id_kandang=%s, id_pakan=%s, id_pengguna=%s, tanggal=%s, jumlah=%s, "
                "keterangan=%s WHERE id_pemberian=%s",
                (v["id_kandang"], v["id_pakan"], v["id_pengguna"], v["tanggal"], v["jumlah"], v["keterangan"], rid))
    except Error as e:
        st.error(friendly_db_error(e))
        return
    flash("Catatan pemberian pakan berhasil diperbarui.")
    st.rerun()


def _tab_hapus():
    rid = _pilih("pakan_del_pick", False)
    if rid is None:
        return
    st.warning(f"Anda akan menghapus catatan pemberian pakan **#{rid}**. Tindakan ini tidak dapat dibatalkan.")
    yakin = st.checkbox("Saya yakin ingin menghapus catatan ini", key=f"pakan_del_yakin_{rid}")
    if st.button("🗑️ Hapus Catatan", type="primary", disabled=not yakin, key=f"pakan_del_btn_{rid}"):
        try:
            execute("DELETE FROM Pemberian_Pakan WHERE id_pemberian = %s", (rid,))
        except Error as e:
            st.error(friendly_db_error(e))
            return
        flash("Catatan pemberian pakan berhasil dihapus.")
        st.rerun()


def render():
    require_role("admin", "peternak")
    me = current_user()
    st.title("🥬 Pemberian Pakan")
    show_flash()
    if me["role"] == "admin":
        tabs = st.tabs(["📋 Riwayat", "➕ Catat Pakan", "✏️ Ubah", "🗑️ Hapus"])
        with tabs[0]: _tab_riwayat()
        with tabs[1]: _tab_catat()
        with tabs[2]: _tab_ubah()
        with tabs[3]: _tab_hapus()
    else:
        tabs = st.tabs(["📋 Riwayat", "➕ Catat Pakan", "✏️ Ubah"])
        with tabs[0]: _tab_riwayat()
        with tabs[1]: _tab_catat()
        with tabs[2]: _tab_ubah()
