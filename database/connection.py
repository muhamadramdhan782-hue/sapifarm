"""Koneksi MySQL dan helper query (semua query memakai parameter, bukan string gabungan)."""
import os
import threading
from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from mysql.connector import Error, pooling

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

_pool = None
_lock = threading.Lock()


def _config() -> dict:
    return {
        "host": os.getenv("DB_HOST", "127.0.0.1"),
        "port": int(os.getenv("DB_PORT", "3306")),
        "user": os.getenv("DB_USER", "sapifarm_app"),
        "password": os.getenv("DB_PASSWORD", "SapiFarm#123"),
        "database": os.getenv("DB_NAME", "db_ternak_sapi_perah"),
        "charset": "utf8mb4",
        "collation": "utf8mb4_unicode_ci",
        "connection_timeout": 5,
    }


def _get_pool():
    global _pool
    with _lock:
        if _pool is None:
            _pool = pooling.MySQLConnectionPool(
                pool_name="sapifarm_pool", pool_size=5, pool_reset_session=True, **_config()
            )
        return _pool


def get_connection():
    conn = _get_pool().get_connection()
    conn.ping(reconnect=True, attempts=2, delay=0)  # sambungkan ulang jika koneksi sudah putus
    return conn


def test_connection():
    """Mengembalikan (berhasil: bool, pesan: str)."""
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT DATABASE()")
        nama_db = cur.fetchone()[0]
        cur.close()
        conn.close()
        return True, f"Terhubung ke database '{nama_db}'"
    except Error as e:
        return False, friendly_db_error(e)
    except Exception as e:  # pool gagal dibuat dsb.
        return False, f"Gagal terhubung ke database: {e}"


def friendly_db_error(e: Exception) -> str:
    """Ubah error MySQL menjadi pesan yang mudah dipahami pengguna."""
    errno = getattr(e, "errno", None)
    if errno == 1451:
        return "Data tidak bisa dihapus karena masih dipakai oleh data lain."
    if errno == 1452:
        return "Data referensi (kandang/ras/pengguna/dll.) tidak valid atau tidak ditemukan."
    if errno == 1062:
        return "Data duplikat: nilai tersebut sudah digunakan."
    if errno in (2003, 2002, 2013):
        return "Server MySQL tidak dapat dihubungi. Pastikan MySQL di Laragon sudah menyala (Start All)."
    if errno == 1045:
        return "Username atau password MySQL salah. Periksa file .env."
    if errno == 1049:
        return "Database belum ada. Jalankan schema.sql dan seed.sql terlebih dahulu."
    return f"Terjadi kesalahan database: {e}"


def _to_numeric(df: pd.DataFrame) -> pd.DataFrame:
    for col in df.columns:
        if df[col].map(lambda v: isinstance(v, Decimal)).any():
            df[col] = pd.to_numeric(df[col])
    return df


def fetch_all(sql: str, params=None) -> list:
    conn = get_connection()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(sql, params or ())
        rows = cur.fetchall()
        cur.close()
        return rows
    finally:
        conn.close()


def fetch_one(sql: str, params=None):
    rows = fetch_all(sql, params)
    return rows[0] if rows else None


def query_df(sql: str, params=None) -> pd.DataFrame:
    """Jalankan SELECT dan kembalikan DataFrame Pandas (kolom Decimal diubah ke angka)."""
    rows = fetch_all(sql, params)
    df = pd.DataFrame(rows)
    return _to_numeric(df) if not df.empty else df


def execute(sql: str, params=None):
    """INSERT/UPDATE/DELETE tunggal. Mengembalikan (jumlah_baris, id_terakhir)."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(sql, params or ())
        conn.commit()
        hasil = (cur.rowcount, cur.lastrowid)
        cur.close()
        return hasil
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@contextmanager
def transaction():
    """Beberapa query dalam satu transaksi (commit jika sukses, rollback jika gagal).

    with transaction() as cur:
        cur.execute("INSERT ...", (..))
        cur.execute("UPDATE ...", (..))
    """
    conn = get_connection()
    cur = conn.cursor(dictionary=True)
    try:
        yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()
