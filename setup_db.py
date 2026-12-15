"""Membuat database SapiFarm lengkap (tabel + data dummy + akun aplikasi) dengan satu perintah.

Cara pakai (di terminal, venv aktif):
    python setup_db.py

Skrip akan menanyakan alamat server MySQL, port, dan akun admin MySQL (root).
Opsi tanpa pertanyaan:  python setup_db.py --port 3306 --user root --password "" --reset
"""
import argparse
import getpass
import socket
import sys
from pathlib import Path

import mysql.connector
from mysql.connector import Error

BASE = Path(__file__).resolve().parent
SQL_DIR = BASE / "database"
NAMA_DB = "db_ternak_sapi_perah"


def pisah_pernyataan(sql: str) -> list:
    """Pecah isi file .sql menjadi pernyataan satuan (aman terhadap titik koma di dalam teks)."""
    hasil, buf, kutip, i = [], [], None, 0
    while i < len(sql):
        ch = sql[i]
        if kutip:
            buf.append(ch)
            if ch == "\\" and i + 1 < len(sql):
                buf.append(sql[i + 1]); i += 1
            elif ch == kutip:
                if i + 1 < len(sql) and sql[i + 1] == kutip:
                    buf.append(sql[i + 1]); i += 1
                else:
                    kutip = None
        elif ch in ("'", '"', "`"):
            kutip = ch; buf.append(ch)
        elif sql.startswith("--", i) and (i + 2 >= len(sql) or sql[i + 2] in " \t\r\n"):
            j = sql.find("\n", i)
            i = len(sql) if j == -1 else j
            continue
        elif ch == ";":
            s = "".join(buf).strip()
            if s:
                hasil.append(s)
            buf = []
        else:
            buf.append(ch)
        i += 1
    sisa = "".join(buf).strip()
    if sisa:
        hasil.append(sisa)
    return hasil


def jalankan_file(cur, nama_file: str) -> int:
    pernyataan = pisah_pernyataan((SQL_DIR / nama_file).read_text(encoding="utf-8"))
    for s in pernyataan:
        cur.execute(s)
        if cur.with_rows:
            cur.fetchall()
    return len(pernyataan)


def port_terbuka(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.6):
            return True
    except OSError:
        return False


def tanya(pesan: str, default: str = "") -> str:
    jawab = input(f"{pesan}" + (f" [{default}]" if default else "") + ": ").strip()
    return jawab or default


def baca_env() -> dict:
    env = {}
    for nama in (".env", ".env.example"):
        p = BASE / nama
        if p.exists():
            for baris in p.read_text(encoding="utf-8").splitlines():
                if "=" in baris and not baris.lstrip().startswith("#"):
                    k, v = baris.split("=", 1)
                    env.setdefault(k.strip(), v.strip())
    return env


def tulis_env(host: str, port: int, user: str, password: str):
    isi = (f"# Dibuat otomatis oleh setup_db.py\nDB_HOST={host}\nDB_PORT={port}\nDB_USER={user}\n"
           f"DB_PASSWORD={password}\nDB_NAME={NAMA_DB}\n")
    (BASE / ".env").write_text(isi, encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description="Membuat database SapiFarm.")
    ap.add_argument("--host", default=None)
    ap.add_argument("--port", type=int, default=None)
    ap.add_argument("--user", default=None, help="akun admin MySQL (biasanya root)")
    ap.add_argument("--password", default=None, help="password akun admin MySQL")
    ap.add_argument("--reset", action="store_true", help="hapus database lama tanpa bertanya")
    ap.add_argument("--akun-demo", action="store_true", help="jalankan juga grants.sql (akun DCL contoh)")
    a = ap.parse_args()

    print("=" * 60)
    print(" SapiFarm - pembuatan database")
    print("=" * 60)
    host = a.host or tanya("Alamat server MySQL", "127.0.0.1")
    if a.port is None:
        terbuka = [p for p in (3306, 3307) if port_terbuka(host, p)]
        if terbuka:
            print(f"Server MySQL terdeteksi di port: {', '.join(map(str, terbuka))}")
        else:
            print("Peringatan: tidak ada server MySQL di port 3306/3307. Pastikan MySQL/Laragon sudah menyala.")
        port = int(tanya("Port MySQL", str(terbuka[0] if terbuka else 3306)))
    else:
        port = a.port
    user = a.user or tanya("Akun admin MySQL", "root")
    if a.password is None:
        password = getpass.getpass("Password akun admin MySQL (tekan Enter jika kosong): ")
    else:
        password = a.password

    env = baca_env()
    app_user = env.get("DB_USER", "sapifarm_app")
    app_pass = env.get("DB_PASSWORD", "SapiFarm#123")

    try:
        conn = mysql.connector.connect(host=host, port=port, user=user, password=password, connection_timeout=8)
    except Error as e:
        print(f"\n[GAGAL] Tidak bisa terhubung ke MySQL: {e}")
        print("Periksa: MySQL menyala, port benar (3306 atau 3307), dan password admin benar.")
        sys.exit(1)
    cur = conn.cursor()
    print(f"\nTerhubung ke MySQL {conn.server_info} di {host}:{port}")

    cur.execute("SHOW DATABASES LIKE %s", (NAMA_DB,))
    if cur.fetchall():
        if not a.reset:
            print(f"\nDatabase '{NAMA_DB}' sudah ada. Membuat ulang akan MENGHAPUS semua datanya.")
            if tanya("Ketik YA untuk menghapus dan membuat ulang", "tidak").strip().upper() != "YA":
                print("Dibatalkan. Database lama tidak diubah.")
                conn.close()
                return
        cur.execute(f"DROP DATABASE `{NAMA_DB}`")
        print("Database lama dihapus.")

    try:
        print(f"Membuat tabel (schema.sql) ........ {jalankan_file(cur, 'schema.sql')} pernyataan")
        print(f"Mengisi data dummy (seed.sql) ..... {jalankan_file(cur, 'seed.sql')} pernyataan")
        conn.commit()
        for host_akun in ("localhost", "127.0.0.1"):
            cur.execute("CREATE USER IF NOT EXISTS %s@%s IDENTIFIED BY %s", (app_user, host_akun, app_pass))
            cur.execute("ALTER USER %s@%s IDENTIFIED BY %s", (app_user, host_akun, app_pass))
            cur.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON `{NAMA_DB}`.* TO %s@%s", (app_user, host_akun))
        cur.execute("FLUSH PRIVILEGES")
        print(f"Membuat akun aplikasi '{app_user}' ... selesai")
        if a.akun_demo:
            print(f"Menjalankan grants.sql (akun contoh) ... {jalankan_file(cur, 'grants.sql')} pernyataan")
    except Error as e:
        print(f"\n[GAGAL] {e}")
        conn.close()
        sys.exit(1)
    conn.close()

    tulis_env(host, port, app_user, app_pass)
    print("File .env diperbarui.")

    try:  # verifikasi memakai akun aplikasi
        c2 = mysql.connector.connect(host=host, port=port, user=app_user, password=app_pass, database=NAMA_DB)
        k = c2.cursor()
        k.execute("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = %s", (NAMA_DB,))
        n_tabel = k.fetchone()[0]
        k.execute("SELECT COUNT(*) FROM Pengguna"); n_user = k.fetchone()[0]
        k.execute("SELECT COUNT(*) FROM Sapi"); n_sapi = k.fetchone()[0]
        c2.close()
    except Error as e:
        print(f"\n[GAGAL] Akun aplikasi tidak bisa masuk: {e}")
        sys.exit(1)

    print("\n" + "=" * 60)
    print(f" BERHASIL: {n_tabel} tabel, {n_user} pengguna, {n_sapi} sapi")
    print("=" * 60)
    print(" Akun uji coba:")
    print("   admin      / admin123      (administrator)")
    print("   peternak1  / peternak123   (peternak)")
    print("   dokter1    / dokter123     (dokter hewan)")
    print("\n Jalankan aplikasi:  streamlit run app.py   (atau klik dua kali jalankan.bat)")


if __name__ == "__main__":
    main()
