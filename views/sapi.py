"""CRUD Data Sapi."""
from datetime import date

from database.connection import fetch_one, query_df
from utils.crud import CrudConfig, Field, render_crud
import re

STATUS_NONAKTIF = ("dijual", "mati")


def _opsi_ras():
    df = query_df("SELECT id_ras, nama_ras FROM Ras_Sapi ORDER BY nama_ras")
    return [(int(r.id_ras), r.nama_ras) for r in df.itertuples()] if not df.empty else []


def _opsi_kandang():
    df = query_df("SELECT id_kandang, nama_kandang FROM Kandang ORDER BY nama_kandang")
    return [(int(r.id_kandang), r.nama_kandang) for r in df.itertuples()] if not df.empty else []


def _validate(values, record_id):
    errors = []
    if not re.fullmatch(r"[A-Za-z0-9_\-]+", values["kode_sapi"]):
        errors.append("Kode sapi hanya boleh berisi huruf, angka, tanda minus, dan underscore (contoh: SP-007).")
    if values["status_sapi"] not in STATUS_NONAKTIF:
        kandang = fetch_one("SELECT nama_kandang, kapasitas FROM Kandang WHERE id_kandang = %s", (values["id_kandang"],))
        terisi = fetch_one(
            "SELECT COUNT(*) AS n FROM Sapi WHERE id_kandang = %s AND id_sapi <> %s "
            "AND status_sapi NOT IN ('dijual', 'mati')", (values["id_kandang"], record_id or 0),
        )["n"]
        if kandang and kandang["kapasitas"] is not None and terisi >= kandang["kapasitas"]:
            errors.append(f"{kandang['nama_kandang']} sudah penuh ({terisi}/{kandang['kapasitas']} ekor).")
    return errors


CONFIG = CrudConfig(
    key="sapi", title="Data Sapi", icon="🐄", table="Sapi", pk="id_sapi",
    list_sql=(
        "SELECT s.id_sapi, s.kode_sapi, r.nama_ras, k.nama_kandang, s.jenis_kelamin, s.tanggal_lahir, s.status_sapi "
        "FROM Sapi s JOIN Ras_Sapi r ON r.id_ras = s.id_ras JOIN Kandang k ON k.id_kandang = s.id_kandang "
        "ORDER BY s.kode_sapi"
    ),
    columns={"id_sapi": "ID", "kode_sapi": "Kode Sapi", "nama_ras": "Ras", "nama_kandang": "Kandang",
             "jenis_kelamin": "Jenis Kelamin", "tanggal_lahir": "Tanggal Lahir", "status_sapi": "Status"},
    fields=[
        Field("kode_sapi", "Kode Sapi", required=True, max_length=50, unique=True, help="Contoh: SP-007"),
        Field("id_ras", "Ras Sapi", "select", required=True, options=_opsi_ras),
        Field("id_kandang", "Kandang", "select", required=True, options=_opsi_kandang),
        Field("jenis_kelamin", "Jenis Kelamin", "select", required=True, options=["betina", "jantan"]),
        Field("tanggal_lahir", "Tanggal Lahir", "date", max_value=date.today()),
        Field("status_sapi", "Status", "select", required=True, options=["aktif", "sakit", "dijual", "mati"]),
    ],
    label_fn=lambda r: r["kode_sapi"],
    usage_checks=[
        ("SELECT COUNT(*) AS n FROM Pemeriksaan_Kesehatan WHERE id_sapi = %s", "riwayat pemeriksaan kesehatan"),
        ("SELECT COUNT(*) AS n FROM Vaksinasi WHERE id_sapi = %s", "riwayat vaksinasi"),
    ],
    validate=_validate,
    date_cols=("tanggal_lahir",),
    intro="Kelola data sapi. Sapi yang sudah memiliki riwayat kesehatan tidak dapat dihapus; ubah statusnya saja.",
)


def render():
    render_crud(CONFIG)
