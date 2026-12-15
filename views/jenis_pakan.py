"""CRUD Jenis Pakan."""
from utils.crud import CrudConfig, Field, render_crud

CONFIG = CrudConfig(
    key="jenis_pakan", title="Jenis Pakan", icon="🌾", table="Jenis_Pakan", pk="id_pakan",
    list_sql="SELECT id_pakan, nama_pakan, satuan, deskripsi FROM Jenis_Pakan ORDER BY nama_pakan",
    columns={"id_pakan": "ID", "nama_pakan": "Nama Pakan", "satuan": "Satuan", "deskripsi": "Deskripsi"},
    fields=[
        Field("nama_pakan", "Nama Pakan", required=True, max_length=100, unique=True),
        Field("satuan", "Satuan", "select", required=True, options=["kg", "liter", "ton", "karung"]),
        Field("deskripsi", "Deskripsi", "textarea"),
    ],
    label_fn=lambda r: r["nama_pakan"],
    usage_checks=[("SELECT COUNT(*) AS n FROM Pemberian_Pakan WHERE id_pakan = %s", "catatan pemberian pakan")],
    intro="Kelola jenis pakan yang digunakan di peternakan.",
)


def render():
    render_crud(CONFIG)
