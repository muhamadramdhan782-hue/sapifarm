"""CRUD Kandang."""
from database.connection import fetch_one
from utils.crud import CrudConfig, Field, render_crud


def _validate(values, record_id):
    errors = []
    if record_id:
        n = fetch_one("SELECT COUNT(*) AS n FROM Sapi WHERE id_kandang = %s "
                      "AND status_sapi NOT IN ('dijual', 'mati')", (record_id,))["n"]
        if values["kapasitas"] < n:
            errors.append(f"Kapasitas tidak boleh lebih kecil dari jumlah sapi yang menempati kandang ({n} ekor).")
    return errors


CONFIG = CrudConfig(
    key="kandang", title="Kandang", icon="🏠", table="Kandang", pk="id_kandang",
    list_sql=(
        "SELECT k.id_kandang, k.nama_kandang, k.kapasitas, "
        "(SELECT COUNT(*) FROM Sapi s WHERE s.id_kandang = k.id_kandang "
        " AND s.status_sapi NOT IN ('dijual', 'mati')) AS terisi "
        "FROM Kandang k ORDER BY k.nama_kandang"
    ),
    columns={"id_kandang": "ID", "nama_kandang": "Nama Kandang", "kapasitas": "Kapasitas (ekor)", "terisi": "Terisi (ekor)"},
    fields=[
        Field("nama_kandang", "Nama Kandang", required=True, max_length=100, unique=True),
        Field("kapasitas", "Kapasitas (ekor)", "int", required=True, min_value=1, max_value=10000),
    ],
    label_fn=lambda r: r["nama_kandang"],
    usage_checks=[
        ("SELECT COUNT(*) AS n FROM Sapi WHERE id_kandang = %s", "data sapi"),
        ("SELECT COUNT(*) AS n FROM Pemberian_Pakan WHERE id_kandang = %s", "catatan pemberian pakan"),
    ],
    validate=_validate,
    intro="Kelola kandang dan kapasitasnya.",
)


def render():
    render_crud(CONFIG)
