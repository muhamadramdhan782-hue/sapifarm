"""CRUD Ras Sapi. Stok susu (volume_susu) dikelola otomatis oleh aplikasi, bukan diedit manual."""
from utils.crud import CrudConfig, Field, render_crud
from utils.helpers import format_angka, format_rupiah


def _validate(values, record_id):
    if values["harga_per_liter"] <= 0:
        return ["Harga per liter harus lebih dari 0."]
    return []


CONFIG = CrudConfig(
    key="ras_sapi", title="Ras Sapi", icon="🧬", table="Ras_Sapi", pk="id_ras",
    list_sql="SELECT id_ras, nama_ras, harga_per_liter, volume_susu, deskripsi FROM Ras_Sapi ORDER BY nama_ras",
    columns={"id_ras": "ID", "nama_ras": "Nama Ras", "harga_per_liter": "Harga per Liter",
             "volume_susu": "Stok Susu (liter)", "deskripsi": "Deskripsi"},
    fields=[
        Field("nama_ras", "Nama Ras", required=True, max_length=100, unique=True),
        Field("harga_per_liter", "Harga per Liter (Rp)", "decimal", required=True, min_value=0.0, max_value=100000000.0),
        Field("volume_susu", "Stok Susu", "decimal", in_form=False),
        Field("deskripsi", "Deskripsi", "textarea"),
    ],
    label_fn=lambda r: r["nama_ras"],
    usage_checks=[
        ("SELECT COUNT(*) AS n FROM Sapi WHERE id_ras = %s", "data sapi"),
        ("SELECT COUNT(*) AS n FROM Detail_Produksi_Susu WHERE id_ras = %s", "catatan produksi susu"),
        ("SELECT COUNT(*) AS n FROM Detail_Penjualan WHERE id_ras = %s", "detail penjualan"),
    ],
    validate=_validate,
    formatters={"harga_per_liter": format_rupiah, "volume_susu": format_angka},
    intro="Stok susu bertambah otomatis saat produksi dicatat dan berkurang saat penjualan dicatat, "
          "sehingga tidak dapat diubah manual.",
)


def render():
    render_crud(CONFIG)
