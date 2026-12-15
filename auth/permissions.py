"""Daftar menu dan hak akses per role."""
from dataclasses import dataclass

ADMIN, PETERNAK, DOKTER = "admin", "peternak", "dokter_hewan"
SEMUA = (ADMIN, PETERNAK, DOKTER)


@dataclass(frozen=True)
class Menu:
    key: str
    label: str
    icon: str
    module: str          # nama file di folder views/
    akses: tuple         # role yang boleh membuka menu
    edit: tuple = (ADMIN,)  # role yang boleh tambah/ubah/hapus (untuk menu CRUD master)


MENUS = (
    Menu("dashboard", "Dashboard", "📊", "dashboard", SEMUA),
    Menu("pengguna", "Pengguna", "👥", "pengguna", (ADMIN,)),
    Menu("kandang", "Kandang", "🏠", "kandang", SEMUA),
    Menu("jenis_pakan", "Jenis Pakan", "🌾", "jenis_pakan", (ADMIN,)),
    Menu("pabrik", "Pabrik Pelanggan", "🏭", "pabrik_pelanggan", (ADMIN,)),
    Menu("ras_sapi", "Ras Sapi", "🧬", "ras_sapi", SEMUA),
    Menu("sapi", "Data Sapi", "🐄", "sapi", SEMUA),
    Menu("pakan", "Pemberian Pakan", "🥬", "pemberian_pakan", (ADMIN, PETERNAK), (ADMIN, PETERNAK)),
    Menu("produksi", "Produksi Susu", "🥛", "produksi_susu", (ADMIN, PETERNAK), (ADMIN, PETERNAK)),
    Menu("kesehatan", "Kesehatan Sapi", "💉", "kesehatan", (ADMIN, DOKTER), (ADMIN, DOKTER)),
    Menu("penjualan", "Penjualan Susu", "💰", "penjualan", (ADMIN,), (ADMIN,)),
    Menu("laporan", "Laporan", "📑", "laporan", SEMUA, SEMUA),
)

_BY_KEY = {m.key: m for m in MENUS}


def allowed_menus(role: str) -> list:
    return [m for m in MENUS if role in m.akses]


def get_menu(key: str):
    return _BY_KEY.get(key)


def can_access(role: str, key: str) -> bool:
    m = _BY_KEY.get(key)
    return bool(m and role in m.akses)


def can_edit(role: str, key: str) -> bool:
    m = _BY_KEY.get(key)
    return bool(m and role in m.edit)
