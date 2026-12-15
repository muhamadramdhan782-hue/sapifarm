"""Pengelolaan stok susu (Ras_Sapi.volume_susu) secara aman di dalam transaksi database.

Aturan: stok = total produksi - total penjualan per ras.
 - produksi dicatat   -> stok bertambah
 - penjualan dicatat  -> stok berkurang (ditolak jika melebihi stok)
 - transaksi diubah atau dihapus -> stok disesuaikan
Semua perubahan dilakukan dalam satu transaksi (rollback otomatis jika ada yang gagal).
"""
from decimal import Decimal


class StokError(Exception):
    """Stok susu tidak mencukupi atau data ras tidak ditemukan."""


def desimal(nilai) -> Decimal:
    return Decimal(str(round(float(nilai), 2)))


def ubah_stok(cur, id_ras: int, delta: Decimal):
    """Tambah (delta > 0) atau kurangi (delta < 0) stok satu ras. `cur` = kursor dari transaction()."""
    cur.execute("SELECT nama_ras, volume_susu FROM Ras_Sapi WHERE id_ras = %s FOR UPDATE", (id_ras,))
    row = cur.fetchone()
    if row is None:
        raise StokError("Ras sapi tidak ditemukan.")
    baru = row["volume_susu"] + delta
    if baru < 0:
        raise StokError(
            f"Stok susu {row['nama_ras']} tidak mencukupi: tersedia {row['volume_susu']:.2f} liter, "
            f"dibutuhkan {abs(delta):.2f} liter."
        )
    cur.execute("UPDATE Ras_Sapi SET volume_susu = %s WHERE id_ras = %s", (baru, id_ras))
