"""Autentikasi: hash bcrypt, login, logout, pembuatan pengguna, dan pembatasan role."""
import time

import bcrypt
import streamlit as st
from mysql.connector import Error

from database.connection import execute, fetch_one, friendly_db_error
from utils.validators import (
    validate_password, validate_required, validate_role, validate_username,
)

MAKS_GAGAL = 5       # percobaan login gagal berturut-turut
KUNCI_DETIK = 30     # lama tunggu setelah terlalu banyak gagal

# Hash palsu untuk menyamakan waktu proses saat username tidak ditemukan
_DUMMY_HASH = bcrypt.hashpw(b"dummy", bcrypt.gensalt(12))


# ---------- bcrypt ----------
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(12)).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))
    except (ValueError, AttributeError):
        return False


# ---------- login / logout ----------
def authenticate(username: str, password: str):
    """Mengembalikan (data_pengguna | None, pesan_error | None)."""
    errors = validate_required(username, "Username") + validate_required(password, "Password")
    if errors:
        return None, " ".join(errors)
    try:
        row = fetch_one(
            "SELECT id_pengguna, nama_pengguna, username, password, role "
            "FROM Pengguna WHERE username = %s",
            (username.strip(),),
        )
    except Error as e:
        return None, friendly_db_error(e)

    if row is None:
        bcrypt.checkpw(password.encode("utf-8"), _DUMMY_HASH)
        return None, "Username atau password salah."
    if not verify_password(password, row["password"]):
        return None, "Username atau password salah."

    return {
        "id": row["id_pengguna"],
        "nama": row["nama_pengguna"],
        "username": row["username"],
        "role": row["role"],
    }, None


def sisa_kunci() -> int:
    """Sisa detik penguncian login (0 jika tidak terkunci)."""
    sampai = st.session_state.get("login_kunci_sampai", 0)
    return max(0, int(sampai - time.time()))


def login(username: str, password: str):
    """Proses login. Mengembalikan (berhasil, pesan)."""
    sisa = sisa_kunci()
    if sisa > 0:
        return False, f"Terlalu banyak percobaan gagal. Coba lagi dalam {sisa} detik."

    user, error = authenticate(username, password)
    if user is None:
        gagal = st.session_state.get("login_gagal", 0) + 1
        st.session_state["login_gagal"] = gagal
        if gagal >= MAKS_GAGAL:
            st.session_state["login_kunci_sampai"] = time.time() + KUNCI_DETIK
            st.session_state["login_gagal"] = 0
            return False, f"Terlalu banyak percobaan gagal. Coba lagi dalam {KUNCI_DETIK} detik."
        return False, error

    st.session_state["login_gagal"] = 0
    st.session_state["user"] = user
    return True, f"Selamat datang, {user['nama']}!"


def logout():
    for key in list(st.session_state.keys()):
        del st.session_state[key]


def is_logged_in() -> bool:
    return "user" in st.session_state


def current_user():
    return st.session_state.get("user")


def require_role(*roles):
    """Hentikan halaman jika role pengguna tidak termasuk daftar `roles`."""
    user = current_user()
    if not user or user["role"] not in roles:
        st.error("🚫 Anda tidak memiliki hak akses ke halaman ini.")
        st.stop()
    return user


# ---------- registrasi / penambahan pengguna ----------
def create_user(nama: str, username: str, password: str, role: str):
    """Tambah pengguna baru dengan password bcrypt. Mengembalikan (berhasil, pesan)."""
    errors = (
        validate_required(nama, "Nama")
        + validate_username(username)
        + validate_password(password)
        + validate_role(role)
    )
    if errors:
        return False, " ".join(errors)
    try:
        execute(
            "INSERT INTO Pengguna (nama_pengguna, username, password, role) "
            "VALUES (%s, %s, %s, %s)",
            (nama.strip(), username.strip(), hash_password(password), role),
        )
    except Error as e:
        if getattr(e, "errno", None) == 1062:
            return False, "Username sudah dipakai, pilih username lain."
        return False, friendly_db_error(e)
    return True, f"Pengguna '{username.strip()}' berhasil ditambahkan."
