"""CRUD Pengguna (password disimpan dengan bcrypt)."""
import streamlit as st

from database.connection import fetch_one
from utils.crud import CrudConfig, Field, render_crud
from utils.validators import validate_username

ROLE_LABEL = {"admin": "Administrator", "peternak": "Peternak", "dokter_hewan": "Dokter Hewan"}


def _jumlah_admin_lain(record_id) -> int:
    return fetch_one("SELECT COUNT(*) AS n FROM Pengguna WHERE role = 'admin' AND id_pengguna <> %s",
                     (record_id or 0,))["n"]


def _validate(values, record_id):
    errors = validate_username(values["username"])
    if record_id:
        me = st.session_state.get("user", {})
        if record_id == me.get("id") and values["role"] != "admin":
            errors.append("Anda tidak dapat mengubah role akun Anda sendiri.")
        else:
            lama = fetch_one("SELECT role FROM Pengguna WHERE id_pengguna = %s", (record_id,))
            if lama and lama["role"] == "admin" and values["role"] != "admin" and _jumlah_admin_lain(record_id) == 0:
                errors.append("Admin terakhir tidak boleh diubah rolenya.")
    return errors


def _can_delete(record, user):
    if record["id_pengguna"] == user["id"]:
        return False, "Anda tidak dapat menghapus akun yang sedang digunakan."
    if record["role"] == "admin" and _jumlah_admin_lain(record["id_pengguna"]) == 0:
        return False, "Admin terakhir tidak dapat dihapus."
    return True, ""


def _after_save(record_id, values):
    me = st.session_state.get("user")
    if me and record_id == me["id"]:  # perbarui nama di sidebar jika mengubah akun sendiri
        me["nama"], me["username"] = values["nama_pengguna"], values["username"]


CONFIG = CrudConfig(
    key="pengguna", title="Pengguna", icon="👥", table="Pengguna", pk="id_pengguna",
    list_sql="SELECT id_pengguna, nama_pengguna, username, role FROM Pengguna ORDER BY nama_pengguna",
    columns={"id_pengguna": "ID", "nama_pengguna": "Nama", "username": "Username", "role": "Role"},
    fields=[
        Field("nama_pengguna", "Nama Lengkap", required=True, max_length=100),
        Field("username", "Username", required=True, max_length=50, unique=True,
              help="4-50 karakter: huruf, angka, titik, underscore."),
        Field("password", "Password", "password", help="Minimal 6 karakter. Disimpan terenkripsi (bcrypt)."),
        Field("role", "Role", "select", required=True, options=lambda: list(ROLE_LABEL.items())),
    ],
    label_fn=lambda r: f"{r['nama_pengguna']} ({r['username']})",
    usage_checks=[
        ("SELECT COUNT(*) AS n FROM Pemberian_Pakan WHERE id_pengguna = %s", "catatan pemberian pakan"),
        ("SELECT COUNT(*) AS n FROM Pemeriksaan_Kesehatan WHERE id_pengguna = %s", "pemeriksaan kesehatan"),
        ("SELECT COUNT(*) AS n FROM Vaksinasi WHERE id_pengguna = %s", "catatan vaksinasi"),
        ("SELECT COUNT(*) AS n FROM Produksi_Susu WHERE id_pengguna = %s", "catatan produksi susu"),
        ("SELECT COUNT(*) AS n FROM Penjualan WHERE id_pengguna = %s", "transaksi penjualan"),
    ],
    validate=_validate, can_delete=_can_delete, after_save=_after_save,
    intro="Tambah pengguna baru (registrasi), ubah data atau role, dan hapus akun yang belum memiliki catatan.",
)


def render():
    render_crud(CONFIG)
