"""Kesehatan Sapi: pemeriksaan, pengobatan, vaksinasi, dan riwayat kesehatan per sapi."""
from datetime import date, timedelta

import pandas as pd
import streamlit as st
from mysql.connector import Error

from auth.auth import current_user, require_role
from database.connection import execute, fetch_one, friendly_db_error, query_df
from utils.helpers import flash, format_tanggal, pilih_rentang, show_flash

KONDISI = ["Baik", "Sakit", "Sembuh"]
AKSI_DAFTAR, AKSI_TAMBAH, AKSI_UBAH, AKSI_HAPUS = "📋 Daftar", "➕ Tambah", "✏️ Ubah", "🗑️ Hapus"

# Vaksinasi "terpenuhi" jika ada vaksinasi lebih baru untuk sapi dan vaksin yang sama
SUDAH_DIULANG = ("EXISTS (SELECT 1 FROM Vaksinasi x WHERE x.id_sapi = v.id_sapi AND x.nama_vaksin = v.nama_vaksin "
                 "AND x.id_vaksinasi > v.id_vaksinasi AND x.tanggal_vaksinasi >= v.tanggal_vaksinasi)")


def _me():
    return current_user()


def _admin() -> bool:
    return _me()["role"] == "admin"


def _idx(ids, nilai):
    return ids.index(nilai) if nilai in ids else None


def _sapi_opsi(sertakan=None) -> list:
    df = query_df("SELECT s.id_sapi, s.kode_sapi, r.nama_ras, k.nama_kandang, s.status_sapi, s.tanggal_lahir "
                  "FROM Sapi s JOIN Ras_Sapi r ON r.id_ras = s.id_ras JOIN Kandang k ON k.id_kandang = s.id_kandang "
                  "ORDER BY s.kode_sapi")
    return [r for r in df.to_dict("records") if r["status_sapi"] not in ("dijual", "mati") or r["id_sapi"] == sertakan]


def _pemeriksa_opsi() -> list:
    return query_df("SELECT id_pengguna, nama_pengguna FROM Pengguna WHERE role IN ('admin', 'dokter_hewan') "
                    "ORDER BY nama_pengguna").to_dict("records")


def _pilih_sapi(label, prefix, record_id_sapi=None, wajib=True):
    sapi = _sapi_opsi(record_id_sapi)
    ids = [int(s["id_sapi"]) for s in sapi]
    lbl = {int(s["id_sapi"]): f"{s['kode_sapi']} · {s['nama_ras']} · {s['nama_kandang']}" for s in sapi}
    pilihan = st.selectbox(label, ids, index=_idx(ids, record_id_sapi), format_func=lambda i: lbl[i],
                           placeholder="Pilih sapi...", key=f"{prefix}_sapi")
    lahir = next((s["tanggal_lahir"] for s in sapi if int(s["id_sapi"]) == pilihan), None) if pilihan else None
    return pilihan, lahir


def _pilih_pemeriksa(prefix, record):
    me = _me()
    if _admin():
        opsi = _pemeriksa_opsi()
        ids = [int(u["id_pengguna"]) for u in opsi]
        lbl = {int(u["id_pengguna"]): u["nama_pengguna"] for u in opsi}
        awal = record["id_pengguna"] if record else me["id"]
        return st.selectbox("Dicatat oleh *", ids, index=_idx(ids, awal), format_func=lambda i: lbl[i], key=f"{prefix}_oleh")
    pj = record["id_pengguna"] if record else me["id"]
    st.caption(f"Dicatat oleh: **{me['nama'] if pj == me['id'] else 'pengguna lain'}**")
    return pj


def _aksi(kind, boleh_hapus) -> str:
    opsi = [AKSI_DAFTAR, AKSI_TAMBAH, AKSI_UBAH] + ([AKSI_HAPUS] if boleh_hapus else [])
    return st.radio("Aksi", opsi, horizontal=True, key=f"{kind}_aksi", label_visibility="collapsed")


def _tampilkan_errors(errors) -> bool:
    for e in errors:
        st.error(e)
    return bool(errors)


def _simpan(sql, params, pesan, counter_key=None, n=None):
    try:
        execute(sql, params)
    except Error as e:
        st.error(friendly_db_error(e))
        return
    if counter_key:
        st.session_state[counter_key] = n + 1
    flash(pesan)
    st.rerun()


def _hapus_tombol(kind, rid, sql, params_pesan, pesan_ok):
    yakin = st.checkbox("Saya yakin ingin menghapus data ini", key=f"{kind}_del_yakin_{rid}")
    if st.button("🗑️ Hapus Data", type="primary", disabled=not yakin, key=f"{kind}_del_btn_{rid}"):
        try:
            execute(sql, (rid,))
        except Error as e:
            st.error(friendly_db_error(e))
            return
        flash(pesan_ok)
        st.rerun()


# ================================================================ PEMERIKSAAN
def _form_pemeriksaan(prefix, record, tombol):
    kondisi = list(KONDISI)
    if record and record["kondisi_sapi"] and record["kondisi_sapi"] not in kondisi:
        kondisi.append(record["kondisi_sapi"])
    with st.form(f"form_{prefix}"):
        id_sapi, lahir = _pilih_sapi("Sapi *", prefix, record["id_sapi"] if record else None)
        tanggal = st.date_input("Tanggal Pemeriksaan *", value=record["tanggal_pemeriksaan"] if record else date.today(),
                                max_value=date.today(), key=f"{prefix}_tgl", format="DD-MM-YYYY")
        diagnosis = st.text_area("Diagnosis *", value=(record["diagnosis"] or "") if record else "", key=f"{prefix}_diag")
        kond = st.selectbox("Kondisi Sapi *", kondisi, index=_idx(kondisi, record["kondisi_sapi"]) if record else 0,
                            key=f"{prefix}_kond", help="Kondisi 'Sakit' pada pemeriksaan terakhir dihitung sebagai sapi sakit di Dashboard.")
        catatan = st.text_area("Catatan", value=(record["catatan"] or "") if record else "", key=f"{prefix}_cat")
        oleh = _pilih_pemeriksa(prefix, record)
        kirim = st.form_submit_button(tombol, type="primary")
    return {"id_sapi": id_sapi, "lahir": lahir, "tanggal": tanggal, "diagnosis": diagnosis.strip() or None,
            "kondisi": kond, "catatan": catatan.strip() or None, "oleh": oleh}, kirim


def _validasi_pemeriksaan(v) -> list:
    e = []
    if v["id_sapi"] is None: e.append("Sapi wajib dipilih.")
    if not v["diagnosis"]: e.append("Diagnosis wajib diisi.")
    if v["tanggal"] > date.today(): e.append("Tanggal tidak boleh di masa depan.")
    if v["lahir"] and v["tanggal"] < v["lahir"]: e.append("Tanggal pemeriksaan tidak boleh sebelum tanggal lahir sapi.")
    return e


def _daftar_pemeriksaan():
    rentang = pilih_rentang("pemeriksaan_rentang", hari=90)
    sapi = _sapi_opsi()
    c1, c2 = st.columns(2)
    f_sapi = c1.selectbox("Sapi", [None] + [int(s["id_sapi"]) for s in sapi], key="pemeriksaan_f_sapi",
                          format_func=lambda i: "Semua sapi" if i is None else next(s["kode_sapi"] for s in sapi if int(s["id_sapi"]) == i))
    f_kond = c2.selectbox("Kondisi", [None] + KONDISI, key="pemeriksaan_f_kondisi",
                          format_func=lambda k: "Semua kondisi" if k is None else k)
    if rentang is None:
        return
    cond, params = ["pk.tanggal_pemeriksaan BETWEEN %s AND %s"], [rentang[0], rentang[1]]
    if f_sapi: cond.append("pk.id_sapi = %s"); params.append(f_sapi)
    if f_kond: cond.append("pk.kondisi_sapi = %s"); params.append(f_kond)
    df = query_df("SELECT pk.id_pemeriksaan, pk.tanggal_pemeriksaan, s.kode_sapi, pk.diagnosis, pk.kondisi_sapi, "
                  "pk.catatan, u.nama_pengguna FROM Pemeriksaan_Kesehatan pk JOIN Sapi s ON s.id_sapi = pk.id_sapi "
                  "JOIN Pengguna u ON u.id_pengguna = pk.id_pengguna "
                  f"WHERE {' AND '.join(cond)} ORDER BY pk.tanggal_pemeriksaan DESC, pk.id_pemeriksaan DESC", params)
    if df.empty:
        st.info("Belum ada data pemeriksaan pada filter ini.")
        return
    m = st.columns(2)
    m[0].metric("Jumlah pemeriksaan", len(df))
    m[1].metric("Berkondisi sakit", int((df["kondisi_sapi"] == "Sakit").sum()))
    st.dataframe(df.assign(Tanggal=df["tanggal_pemeriksaan"].map(format_tanggal))[
        ["id_pemeriksaan", "Tanggal", "kode_sapi", "diagnosis", "kondisi_sapi", "catatan", "nama_pengguna"]].rename(
        columns={"id_pemeriksaan": "ID", "kode_sapi": "Sapi", "diagnosis": "Diagnosis", "kondisi_sapi": "Kondisi",
                 "catatan": "Catatan", "nama_pengguna": "Dicatat oleh"}), hide_index=True, width="stretch")


def _pilih_data(kind, sql, params, fmt, key):
    df = query_df(sql, params)
    if df.empty:
        st.info("Belum ada data yang dapat dipilih.")
        return None
    rows = {int(r[df.columns[0]]): r for r in df.to_dict("records")}
    return st.selectbox("Pilih data", list(rows), key=key, format_func=lambda i: fmt(i, rows[i]))


def _pemeriksaan_label(i, r):
    return f"#{i} · {format_tanggal(r['tanggal_pemeriksaan'])} · {r['kode_sapi']} · {(r['diagnosis'] or '-')[:40]}"


_SQL_PILIH_PEMERIKSAAN = ("SELECT pk.id_pemeriksaan, pk.tanggal_pemeriksaan, s.kode_sapi, pk.diagnosis "
                          "FROM Pemeriksaan_Kesehatan pk JOIN Sapi s ON s.id_sapi = pk.id_sapi ")


def _sql_pilih(sql, kolom_pj, hanya_milik):
    if hanya_milik:
        return sql + f"WHERE {kolom_pj} = %s ", (_me()["id"],)
    return sql, ()


def _tab_pemeriksaan():
    aksi = _aksi("pemeriksaan", _admin())
    if aksi == AKSI_DAFTAR:
        _daftar_pemeriksaan()
    elif aksi == AKSI_TAMBAH:
        n = st.session_state.get("pemeriksaan_add_n", 0)
        st.caption("Kolom bertanda * wajib diisi.")
        v, kirim = _form_pemeriksaan(f"pemeriksaan_add_{n}", None, "💾 Simpan Pemeriksaan")
        if kirim and not _tampilkan_errors(_validasi_pemeriksaan(v)):
            _simpan("INSERT INTO Pemeriksaan_Kesehatan (id_sapi, id_pengguna, tanggal_pemeriksaan, diagnosis, kondisi_sapi, catatan) "
                    "VALUES (%s, %s, %s, %s, %s, %s)", (v["id_sapi"], v["oleh"], v["tanggal"], v["diagnosis"], v["kondisi"], v["catatan"]),
                    "Pemeriksaan kesehatan berhasil dicatat.", "pemeriksaan_add_n", n)
    elif aksi == AKSI_UBAH:
        if not _admin(): st.caption("Anda hanya dapat mengubah catatan yang Anda buat sendiri.")
        sql, p = _sql_pilih(_SQL_PILIH_PEMERIKSAAN, "pk.id_pengguna", not _admin())
        rid = _pilih_data("pemeriksaan", sql + "ORDER BY pk.tanggal_pemeriksaan DESC, pk.id_pemeriksaan DESC LIMIT 200", p,
                          _pemeriksaan_label, "pemeriksaan_edit_pick")
        if rid is None: return
        rec = fetch_one("SELECT * FROM Pemeriksaan_Kesehatan WHERE id_pemeriksaan = %s", (rid,))
        if rec is None or (not _admin() and rec["id_pengguna"] != _me()["id"]):
            st.warning("Data tidak ditemukan atau bukan milik Anda."); return
        v, kirim = _form_pemeriksaan(f"pemeriksaan_edit_{rid}", rec, "💾 Simpan Perubahan")
        if kirim and not _tampilkan_errors(_validasi_pemeriksaan(v)):
            _simpan("UPDATE Pemeriksaan_Kesehatan SET id_sapi=%s, id_pengguna=%s, tanggal_pemeriksaan=%s, diagnosis=%s, "
                    "kondisi_sapi=%s, catatan=%s WHERE id_pemeriksaan=%s",
                    (v["id_sapi"], v["oleh"], v["tanggal"], v["diagnosis"], v["kondisi"], v["catatan"], rid),
                    "Data pemeriksaan berhasil diperbarui.")
    else:
        rid = _pilih_data("pemeriksaan", _SQL_PILIH_PEMERIKSAAN + "ORDER BY pk.tanggal_pemeriksaan DESC, pk.id_pemeriksaan DESC LIMIT 200",
                          (), _pemeriksaan_label, "pemeriksaan_del_pick")
        if rid is None: return
        n = fetch_one("SELECT COUNT(*) AS n FROM Pengobatan WHERE id_pemeriksaan = %s", (rid,))["n"]
        if n:
            st.error(f"Pemeriksaan #{rid} tidak bisa dihapus karena masih memiliki {n} catatan pengobatan. Hapus pengobatannya terlebih dahulu.")
            return
        st.warning(f"Anda akan menghapus pemeriksaan **#{rid}**. Tindakan ini tidak dapat dibatalkan.")
        _hapus_tombol("pemeriksaan", rid, "DELETE FROM Pemeriksaan_Kesehatan WHERE id_pemeriksaan = %s", None,
                      "Data pemeriksaan berhasil dihapus.")


# ================================================================ PENGOBATAN
def _form_pengobatan(prefix, record, tombol):
    hanya = None if _admin() else _me()["id"]
    sql = _SQL_PILIH_PEMERIKSAAN + ("WHERE pk.id_pengguna = %s " if hanya else "") + "ORDER BY pk.tanggal_pemeriksaan DESC, pk.id_pemeriksaan DESC LIMIT 200"
    df = query_df(sql, (hanya,) if hanya else ())
    rows = {int(r["id_pemeriksaan"]): r for r in df.to_dict("records")}
    if record and record["id_pemeriksaan"] not in rows:
        extra = query_df(_SQL_PILIH_PEMERIKSAAN + "WHERE pk.id_pemeriksaan = %s", (record["id_pemeriksaan"],)).to_dict("records")
        rows.update({int(r["id_pemeriksaan"]): r for r in extra})
    ids = list(rows)
    with st.form(f"form_{prefix}"):
        id_pem = st.selectbox("Berdasarkan Pemeriksaan *", ids, index=_idx(ids, record["id_pemeriksaan"]) if record else None,
                              format_func=lambda i: _pemeriksaan_label(i, rows[i]), placeholder="Pilih pemeriksaan...", key=f"{prefix}_pem")
        obat = st.text_input("Nama Obat *", value=(record["nama_obat"] if record else ""), max_chars=100, key=f"{prefix}_obat")
        dosis = st.text_input("Dosis", value=(record["dosis"] or "") if record else "", max_chars=100, key=f"{prefix}_dosis", help="Contoh: 10 ml")
        tanggal = st.date_input("Tanggal Pengobatan *", value=(record["tanggal_pengobatan"] or date.today()) if record else date.today(),
                                max_value=date.today(), key=f"{prefix}_tgl", format="DD-MM-YYYY")
        ket = st.text_area("Keterangan", value=(record["keterangan"] or "") if record else "", key=f"{prefix}_ket")
        kirim = st.form_submit_button(tombol, type="primary")
    tgl_pem = rows[id_pem]["tanggal_pemeriksaan"] if id_pem else None
    return {"id_pem": id_pem, "tgl_pem": tgl_pem, "obat": obat.strip() or None, "dosis": dosis.strip() or None,
            "tanggal": tanggal, "ket": ket.strip() or None}, kirim


def _validasi_pengobatan(v) -> list:
    e = []
    if v["id_pem"] is None: e.append("Pemeriksaan wajib dipilih.")
    if not v["obat"]: e.append("Nama obat wajib diisi.")
    if v["tanggal"] > date.today(): e.append("Tanggal tidak boleh di masa depan.")
    if v["tgl_pem"] and v["tanggal"] < v["tgl_pem"]:
        e.append(f"Tanggal pengobatan tidak boleh sebelum tanggal pemeriksaan ({format_tanggal(v['tgl_pem'])}).")
    return e


def _daftar_pengobatan():
    rentang = pilih_rentang("pengobatan_rentang", hari=90)
    if rentang is None: return
    df = query_df("SELECT po.id_pengobatan, COALESCE(po.tanggal_pengobatan, pk.tanggal_pemeriksaan) AS tgl, s.kode_sapi, "
                  "pk.diagnosis, po.nama_obat, po.dosis, po.keterangan FROM Pengobatan po "
                  "JOIN Pemeriksaan_Kesehatan pk ON pk.id_pemeriksaan = po.id_pemeriksaan JOIN Sapi s ON s.id_sapi = pk.id_sapi "
                  "WHERE COALESCE(po.tanggal_pengobatan, pk.tanggal_pemeriksaan) BETWEEN %s AND %s "
                  "ORDER BY tgl DESC, po.id_pengobatan DESC", (rentang[0], rentang[1]))
    if df.empty:
        st.info("Belum ada data pengobatan pada periode ini."); return
    st.metric("Jumlah pengobatan", len(df))
    st.dataframe(df.assign(Tanggal=df["tgl"].map(format_tanggal))[
        ["id_pengobatan", "Tanggal", "kode_sapi", "diagnosis", "nama_obat", "dosis", "keterangan"]].rename(
        columns={"id_pengobatan": "ID", "kode_sapi": "Sapi", "diagnosis": "Diagnosis", "nama_obat": "Obat",
                 "dosis": "Dosis", "keterangan": "Keterangan"}), hide_index=True, width="stretch")


_SQL_PILIH_OBAT = ("SELECT po.id_pengobatan, po.nama_obat, po.tanggal_pengobatan, s.kode_sapi, pk.id_pengguna "
                   "FROM Pengobatan po JOIN Pemeriksaan_Kesehatan pk ON pk.id_pemeriksaan = po.id_pemeriksaan "
                   "JOIN Sapi s ON s.id_sapi = pk.id_sapi ")


def _obat_label(i, r):
    return f"#{i} · {format_tanggal(r['tanggal_pengobatan'])} · {r['kode_sapi']} · {r['nama_obat']}"


def _tab_pengobatan():
    aksi = _aksi("pengobatan", _admin())
    if aksi == AKSI_DAFTAR:
        _daftar_pengobatan()
    elif aksi == AKSI_TAMBAH:
        n = st.session_state.get("pengobatan_add_n", 0)
        st.caption("Pengobatan dicatat berdasarkan hasil pemeriksaan.")
        v, kirim = _form_pengobatan(f"pengobatan_add_{n}", None, "💾 Simpan Pengobatan")
        if kirim and not _tampilkan_errors(_validasi_pengobatan(v)):
            _simpan("INSERT INTO Pengobatan (id_pemeriksaan, nama_obat, dosis, tanggal_pengobatan, keterangan) VALUES (%s, %s, %s, %s, %s)",
                    (v["id_pem"], v["obat"], v["dosis"], v["tanggal"], v["ket"]), "Pengobatan berhasil dicatat.", "pengobatan_add_n", n)
    elif aksi == AKSI_UBAH:
        if not _admin(): st.caption("Anda hanya dapat mengubah pengobatan dari pemeriksaan yang Anda buat sendiri.")
        sql, p = _sql_pilih(_SQL_PILIH_OBAT, "pk.id_pengguna", not _admin())
        rid = _pilih_data("pengobatan", sql + "ORDER BY po.id_pengobatan DESC LIMIT 200", p, _obat_label, "pengobatan_edit_pick")
        if rid is None: return
        rec = fetch_one("SELECT po.*, pk.id_pengguna AS pemilik FROM Pengobatan po JOIN Pemeriksaan_Kesehatan pk "
                        "ON pk.id_pemeriksaan = po.id_pemeriksaan WHERE po.id_pengobatan = %s", (rid,))
        if rec is None or (not _admin() and rec["pemilik"] != _me()["id"]):
            st.warning("Data tidak ditemukan atau bukan milik Anda."); return
        v, kirim = _form_pengobatan(f"pengobatan_edit_{rid}", rec, "💾 Simpan Perubahan")
        if kirim and not _tampilkan_errors(_validasi_pengobatan(v)):
            _simpan("UPDATE Pengobatan SET id_pemeriksaan=%s, nama_obat=%s, dosis=%s, tanggal_pengobatan=%s, keterangan=%s WHERE id_pengobatan=%s",
                    (v["id_pem"], v["obat"], v["dosis"], v["tanggal"], v["ket"], rid), "Data pengobatan berhasil diperbarui.")
    else:
        rid = _pilih_data("pengobatan", _SQL_PILIH_OBAT + "ORDER BY po.id_pengobatan DESC LIMIT 200", (), _obat_label, "pengobatan_del_pick")
        if rid is None: return
        st.warning(f"Anda akan menghapus pengobatan **#{rid}**. Tindakan ini tidak dapat dibatalkan.")
        _hapus_tombol("pengobatan", rid, "DELETE FROM Pengobatan WHERE id_pengobatan = %s", None, "Data pengobatan berhasil dihapus.")


# ================================================================ VAKSINASI
def _form_vaksinasi(prefix, record, tombol):
    with st.form(f"form_{prefix}"):
        id_sapi, lahir = _pilih_sapi("Sapi *", prefix, record["id_sapi"] if record else None)
        nama = st.text_input("Nama Vaksin *", value=(record["nama_vaksin"] if record else ""), max_chars=100, key=f"{prefix}_nama",
                             help="Contoh: Vaksin PMK. Nama yang sama dipakai untuk mengenali vaksinasi ulang.")
        tanggal = st.date_input("Tanggal Vaksinasi *", value=record["tanggal_vaksinasi"] if record else date.today(),
                                max_value=date.today(), key=f"{prefix}_tgl", format="DD-MM-YYYY")
        dosis = st.text_input("Dosis", value=(record["dosis"] or "") if record else "", max_chars=100, key=f"{prefix}_dosis", help="Contoh: 2 ml")
        jadwal = st.date_input("Jadwal Vaksin Berikutnya", value=record["jadwal_vaksin_berikutnya"] if record else None,
                               min_value=date(1990, 1, 1), max_value=date(2100, 12, 31), key=f"{prefix}_jadwal", format="DD-MM-YYYY",
                               help="Kosongkan jika tidak ada vaksinasi lanjutan.")
        ket = st.text_area("Keterangan", value=(record["keterangan"] or "") if record else "", key=f"{prefix}_ket")
        oleh = _pilih_pemeriksa(prefix, record)
        kirim = st.form_submit_button(tombol, type="primary")
    return {"id_sapi": id_sapi, "lahir": lahir, "nama": nama.strip() or None, "tanggal": tanggal, "dosis": dosis.strip() or None,
            "jadwal": jadwal, "ket": ket.strip() or None, "oleh": oleh}, kirim


def _validasi_vaksinasi(v, rid=None) -> list:
    e = []
    if v["id_sapi"] is None: e.append("Sapi wajib dipilih.")
    if not v["nama"]: e.append("Nama vaksin wajib diisi.")
    if v["tanggal"] > date.today(): e.append("Tanggal vaksinasi tidak boleh di masa depan.")
    if v["lahir"] and v["tanggal"] < v["lahir"]: e.append("Tanggal vaksinasi tidak boleh sebelum tanggal lahir sapi.")
    if v["jadwal"] and v["jadwal"] <= v["tanggal"]: e.append("Jadwal vaksin berikutnya harus setelah tanggal vaksinasi.")
    if v["id_sapi"] and v["nama"]:
        ada = fetch_one("SELECT COUNT(*) AS n FROM Vaksinasi WHERE id_sapi = %s AND nama_vaksin = %s AND tanggal_vaksinasi = %s "
                        "AND id_vaksinasi <> %s", (v["id_sapi"], v["nama"], v["tanggal"], rid or 0))["n"]
        if ada: e.append("Vaksinasi yang sama untuk sapi ini pada tanggal tersebut sudah tercatat.")
    return e


def status_jadwal(jadwal, diulang) -> str:
    if jadwal is None or pd.isna(jadwal): return "-"
    if diulang: return "✅ Terpenuhi"
    if jadwal < date.today(): return "⚠️ Terlambat"
    if jadwal <= date.today() + timedelta(days=30): return "🔔 Segera"
    return "📅 Terjadwal"


def _jadwal_mendatang():
    df = query_df("SELECT s.kode_sapi, v.nama_vaksin, v.jadwal_vaksin_berikutnya AS jadwal FROM Vaksinasi v "
                  "JOIN Sapi s ON s.id_sapi = v.id_sapi WHERE v.jadwal_vaksin_berikutnya IS NOT NULL "
                  f"AND v.jadwal_vaksin_berikutnya <= DATE_ADD(CURDATE(), INTERVAL 60 DAY) AND NOT {SUDAH_DIULANG} "
                  "ORDER BY v.jadwal_vaksin_berikutnya")
    if df.empty:
        st.success("Tidak ada vaksinasi yang jatuh tempo dalam 60 hari ke depan.")
        return
    df["Status"] = [status_jadwal(j, False) for j in df["jadwal"]]
    df["jadwal"] = df["jadwal"].map(format_tanggal)
    st.warning(f"{len(df)} vaksinasi jatuh tempo atau terlambat (≤ 60 hari).")
    st.dataframe(df.rename(columns={"kode_sapi": "Sapi", "nama_vaksin": "Vaksin", "jadwal": "Jadwal"}), hide_index=True, width="stretch")


def _daftar_vaksinasi():
    st.markdown("**🔔 Jadwal vaksin yang perlu perhatian**")
    _jadwal_mendatang()
    st.markdown("---")
    rentang = pilih_rentang("vaksinasi_rentang", hari=365)
    sapi = _sapi_opsi()
    f_sapi = st.selectbox("Sapi", [None] + [int(s["id_sapi"]) for s in sapi], key="vaksinasi_f_sapi",
                          format_func=lambda i: "Semua sapi" if i is None else next(s["kode_sapi"] for s in sapi if int(s["id_sapi"]) == i))
    if rentang is None: return
    cond, params = ["v.tanggal_vaksinasi BETWEEN %s AND %s"], [rentang[0], rentang[1]]
    if f_sapi: cond.append("v.id_sapi = %s"); params.append(f_sapi)
    df = query_df("SELECT v.id_vaksinasi, v.tanggal_vaksinasi, s.kode_sapi, v.nama_vaksin, v.dosis, v.jadwal_vaksin_berikutnya AS jadwal, "
                  f"v.keterangan, u.nama_pengguna, ({SUDAH_DIULANG}) AS diulang FROM Vaksinasi v JOIN Sapi s ON s.id_sapi = v.id_sapi "
                  f"JOIN Pengguna u ON u.id_pengguna = v.id_pengguna WHERE {' AND '.join(cond)} "
                  "ORDER BY v.tanggal_vaksinasi DESC, v.id_vaksinasi DESC", params)
    if df.empty:
        st.info("Belum ada data vaksinasi pada filter ini."); return
    st.metric("Jumlah vaksinasi", len(df))
    df["Status Jadwal"] = [status_jadwal(j if pd.notna(j) else None, bool(d)) for j, d in zip(df["jadwal"], df["diulang"])]
    st.dataframe(df.assign(Tanggal=df["tanggal_vaksinasi"].map(format_tanggal), Berikutnya=df["jadwal"].map(lambda j: format_tanggal(j) if pd.notna(j) else "-"))[
        ["id_vaksinasi", "Tanggal", "kode_sapi", "nama_vaksin", "dosis", "Berikutnya", "Status Jadwal", "keterangan", "nama_pengguna"]].rename(
        columns={"id_vaksinasi": "ID", "kode_sapi": "Sapi", "nama_vaksin": "Vaksin", "dosis": "Dosis", "keterangan": "Keterangan",
                 "nama_pengguna": "Dicatat oleh"}), hide_index=True, width="stretch")


_SQL_PILIH_VAKSIN = ("SELECT v.id_vaksinasi, v.tanggal_vaksinasi, s.kode_sapi, v.nama_vaksin FROM Vaksinasi v "
                     "JOIN Sapi s ON s.id_sapi = v.id_sapi ")


def _vaksin_label(i, r):
    return f"#{i} · {format_tanggal(r['tanggal_vaksinasi'])} · {r['kode_sapi']} · {r['nama_vaksin']}"


def _tab_vaksinasi():
    aksi = _aksi("vaksinasi", _admin())
    if aksi == AKSI_DAFTAR:
        _daftar_vaksinasi()
    elif aksi == AKSI_TAMBAH:
        n = st.session_state.get("vaksinasi_add_n", 0)
        st.caption("Kolom bertanda * wajib diisi. Isi jadwal berikutnya agar pengingat muncul di Dashboard.")
        v, kirim = _form_vaksinasi(f"vaksinasi_add_{n}", None, "💾 Simpan Vaksinasi")
        if kirim and not _tampilkan_errors(_validasi_vaksinasi(v)):
            _simpan("INSERT INTO Vaksinasi (id_sapi, id_pengguna, nama_vaksin, tanggal_vaksinasi, dosis, jadwal_vaksin_berikutnya, keterangan) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s)", (v["id_sapi"], v["oleh"], v["nama"], v["tanggal"], v["dosis"], v["jadwal"], v["ket"]),
                    "Vaksinasi berhasil dicatat.", "vaksinasi_add_n", n)
    elif aksi == AKSI_UBAH:
        if not _admin(): st.caption("Anda hanya dapat mengubah catatan yang Anda buat sendiri.")
        sql, p = _sql_pilih(_SQL_PILIH_VAKSIN, "v.id_pengguna", not _admin())
        rid = _pilih_data("vaksinasi", sql + "ORDER BY v.tanggal_vaksinasi DESC, v.id_vaksinasi DESC LIMIT 200", p, _vaksin_label, "vaksinasi_edit_pick")
        if rid is None: return
        rec = fetch_one("SELECT * FROM Vaksinasi WHERE id_vaksinasi = %s", (rid,))
        if rec is None or (not _admin() and rec["id_pengguna"] != _me()["id"]):
            st.warning("Data tidak ditemukan atau bukan milik Anda."); return
        v, kirim = _form_vaksinasi(f"vaksinasi_edit_{rid}", rec, "💾 Simpan Perubahan")
        if kirim and not _tampilkan_errors(_validasi_vaksinasi(v, rid)):
            _simpan("UPDATE Vaksinasi SET id_sapi=%s, id_pengguna=%s, nama_vaksin=%s, tanggal_vaksinasi=%s, dosis=%s, "
                    "jadwal_vaksin_berikutnya=%s, keterangan=%s WHERE id_vaksinasi=%s",
                    (v["id_sapi"], v["oleh"], v["nama"], v["tanggal"], v["dosis"], v["jadwal"], v["ket"], rid), "Data vaksinasi berhasil diperbarui.")
    else:
        rid = _pilih_data("vaksinasi", _SQL_PILIH_VAKSIN + "ORDER BY v.tanggal_vaksinasi DESC, v.id_vaksinasi DESC LIMIT 200", (), _vaksin_label, "vaksinasi_del_pick")
        if rid is None: return
        st.warning(f"Anda akan menghapus vaksinasi **#{rid}**. Tindakan ini tidak dapat dibatalkan.")
        _hapus_tombol("vaksinasi", rid, "DELETE FROM Vaksinasi WHERE id_vaksinasi = %s", None, "Data vaksinasi berhasil dihapus.")


# ================================================================ RIWAYAT PER SAPI
def riwayat_sapi(id_sapi: int) -> pd.DataFrame:
    """Gabungan pemeriksaan, pengobatan, dan vaksinasi satu sapi, terurut dari yang terbaru."""
    baris = []
    for r in query_df("SELECT pk.tanggal_pemeriksaan AS tgl, pk.diagnosis, pk.kondisi_sapi, pk.catatan, u.nama_pengguna AS oleh "
                      "FROM Pemeriksaan_Kesehatan pk JOIN Pengguna u ON u.id_pengguna = pk.id_pengguna WHERE pk.id_sapi = %s",
                      (id_sapi,)).to_dict("records"):
        det = f"{r['diagnosis'] or '-'} → kondisi: {r['kondisi_sapi'] or '-'}" + (f" ({r['catatan']})" if r["catatan"] else "")
        baris.append((r["tgl"], "🩺 Pemeriksaan", det, r["oleh"]))
    for r in query_df("SELECT COALESCE(po.tanggal_pengobatan, pk.tanggal_pemeriksaan) AS tgl, po.nama_obat, po.dosis, po.keterangan, "
                      "pk.diagnosis, u.nama_pengguna AS oleh FROM Pengobatan po "
                      "JOIN Pemeriksaan_Kesehatan pk ON pk.id_pemeriksaan = po.id_pemeriksaan "
                      "JOIN Pengguna u ON u.id_pengguna = pk.id_pengguna WHERE pk.id_sapi = %s", (id_sapi,)).to_dict("records"):
        det = f"{r['nama_obat']}" + (f" {r['dosis']}" if r["dosis"] else "") + f" (untuk: {r['diagnosis'] or '-'})" + (f" — {r['keterangan']}" if r["keterangan"] else "")
        baris.append((r["tgl"], "💊 Pengobatan", det, r["oleh"]))
    for r in query_df("SELECT v.tanggal_vaksinasi AS tgl, v.nama_vaksin, v.dosis, v.jadwal_vaksin_berikutnya AS jadwal, v.keterangan, "
                      "u.nama_pengguna AS oleh FROM Vaksinasi v JOIN Pengguna u ON u.id_pengguna = v.id_pengguna WHERE v.id_sapi = %s",
                      (id_sapi,)).to_dict("records"):
        det = f"{r['nama_vaksin']}" + (f" ({r['dosis']})" if r["dosis"] else "")
        if r["jadwal"] is not None and pd.notna(r["jadwal"]): det += f"; berikutnya {format_tanggal(r['jadwal'])}"
        if r["keterangan"]: det += f" — {r['keterangan']}"
        baris.append((r["tgl"], "💉 Vaksinasi", det, r["oleh"]))
    df = pd.DataFrame(baris, columns=["tgl", "Jenis", "Keterangan", "Oleh"])
    return df.sort_values("tgl", ascending=False, kind="stable").reset_index(drop=True) if not df.empty else df


def _tab_riwayat_sapi():
    semua = query_df("SELECT s.id_sapi, s.kode_sapi FROM Sapi s ORDER BY s.kode_sapi").to_dict("records")
    if not semua:
        st.info("Belum ada data sapi."); return
    ids = [int(s["id_sapi"]) for s in semua]
    lbl = {int(s["id_sapi"]): s["kode_sapi"] for s in semua}
    pilih = st.selectbox("Pilih sapi", ids, format_func=lambda i: lbl[i], key="riwayat_sapi_pick")
    info = fetch_one("SELECT s.kode_sapi, r.nama_ras, k.nama_kandang, s.jenis_kelamin, s.tanggal_lahir, s.status_sapi FROM Sapi s "
                     "JOIN Ras_Sapi r ON r.id_ras = s.id_ras JOIN Kandang k ON k.id_kandang = s.id_kandang WHERE s.id_sapi = %s", (pilih,))
    st.markdown(f"**{info['kode_sapi']}** · {info['nama_ras']} · {info['nama_kandang']} · {info['jenis_kelamin'] or '-'} · "
                f"lahir {format_tanggal(info['tanggal_lahir'])} · status **{info['status_sapi'] or '-'}**")
    terakhir = fetch_one("SELECT kondisi_sapi FROM Pemeriksaan_Kesehatan WHERE id_sapi = %s "
                         "ORDER BY tanggal_pemeriksaan DESC, id_pemeriksaan DESC LIMIT 1", (pilih,))
    n = fetch_one("SELECT (SELECT COUNT(*) FROM Pemeriksaan_Kesehatan WHERE id_sapi = %s) AS pem, "
                  "(SELECT COUNT(*) FROM Pengobatan po JOIN Pemeriksaan_Kesehatan pk ON pk.id_pemeriksaan = po.id_pemeriksaan WHERE pk.id_sapi = %s) AS obat, "
                  "(SELECT COUNT(*) FROM Vaksinasi WHERE id_sapi = %s) AS vak", (pilih, pilih, pilih))
    m = st.columns(4)
    m[0].metric("Kondisi terakhir", terakhir["kondisi_sapi"] if terakhir else "-")
    m[1].metric("Pemeriksaan", n["pem"]); m[2].metric("Pengobatan", n["obat"]); m[3].metric("Vaksinasi", n["vak"])
    df = riwayat_sapi(pilih)
    if df.empty:
        st.info("Belum ada riwayat kesehatan untuk sapi ini."); return
    st.dataframe(df.assign(Tanggal=df["tgl"].map(format_tanggal))[["Tanggal", "Jenis", "Keterangan", "Oleh"]], hide_index=True, width="stretch")


def render():
    require_role("admin", "dokter_hewan")
    st.title("💉 Kesehatan Sapi")
    show_flash()
    t1, t2, t3, t4 = st.tabs(["📜 Riwayat Sapi", "🩺 Pemeriksaan", "💊 Pengobatan", "💉 Vaksinasi"])
    with t1: _tab_riwayat_sapi()
    with t2: _tab_pemeriksaan()
    with t3: _tab_pengobatan()
    with t4: _tab_vaksinasi()
