"""CRUD Pabrik Pelanggan."""
from utils.crud import CrudConfig, Field, render_crud

CONFIG = CrudConfig(
    key="pabrik", title="Pabrik Pelanggan", icon="🏭", table="Pabrik_Pelanggan", pk="id_pabrik",
    list_sql="SELECT id_pabrik, nama_pabrik, alamat, no_telepon FROM Pabrik_Pelanggan ORDER BY nama_pabrik",
    columns={"id_pabrik": "ID", "nama_pabrik": "Nama Pabrik", "alamat": "Alamat", "no_telepon": "No. Telepon"},
    fields=[
        Field("nama_pabrik", "Nama Pabrik", required=True, max_length=100, unique=True),
        Field("alamat", "Alamat", "textarea", required=True),
        Field("no_telepon", "No. Telepon", "phone", required=True, max_length=20),
    ],
    label_fn=lambda r: r["nama_pabrik"],
    usage_checks=[("SELECT COUNT(*) AS n FROM Penjualan WHERE id_pabrik = %s", "transaksi penjualan")],
    intro="Kelola data pabrik pembeli susu.",
)


def render():
    render_crud(CONFIG)
