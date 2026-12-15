"""Mesin CRUD generik berbasis konfigurasi (dipakai oleh halaman master data)."""
import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Callable, Optional

import pandas as pd
import streamlit as st
from mysql.connector import Error

from auth.auth import current_user, hash_password
from auth.permissions import can_access, can_edit
from database.connection import execute, fetch_one, friendly_db_error, query_df
from utils.helpers import flash, format_tanggal, show_flash
from utils.validators import validate_password


@dataclass
class Field:
    name: str
    label: str
    kind: str = "text"          # text | textarea | int | decimal | select | date | password | phone
    required: bool = False
    max_length: Optional[int] = None
    options: object = None      # list nilai, atau fungsi yang mengembalikan [(nilai, label), ...]
    min_value: object = None
    max_value: object = None
    unique: bool = False
    help: Optional[str] = None
    in_form: bool = True        # False = hanya tampil di tabel (mis. stok yang diatur otomatis)


@dataclass
class CrudConfig:
    key: str                    # kunci menu (untuk cek hak edit)
    title: str
    icon: str
    table: str
    pk: str
    list_sql: str               # SELECT untuk tabel tampilan (harus memuat kolom pk)
    columns: dict               # {kolom: label tampilan} (urutan = urutan kolom)
    fields: list
    label_fn: Callable          # fungsi(row dict) -> teks untuk pilihan data
    usage_checks: list = field(default_factory=list)   # [(sql_hitung_dengan_%s, "nama pemakai")]
    validate: Optional[Callable] = None                # fungsi(values, record_id) -> [error]
    can_delete: Optional[Callable] = None              # fungsi(record, user) -> (bool, pesan)
    after_save: Optional[Callable] = None              # fungsi(record_id, values)
    formatters: dict = field(default_factory=dict)     # {kolom: fungsi format}
    date_cols: tuple = ()
    intro: str = ""


# ---------------------------------------------------------------- widget
def _pairs(f: Field) -> list:
    raw = f.options() if callable(f.options) else (f.options or [])
    return [o if isinstance(o, tuple) else (o, o) for o in raw]


def _label(f: Field, is_edit: bool) -> str:
    if f.kind == "password":
        return f.label + ("" if is_edit else " *")
    return f.label + (" *" if f.required else "")


def _widget(f: Field, key: str, current, is_edit: bool):
    lbl = _label(f, is_edit)
    if f.kind in ("text", "phone"):
        return st.text_input(lbl, value=current or "", max_chars=f.max_length, key=key, help=f.help)
    if f.kind == "textarea":
        return st.text_area(lbl, value=current or "", key=key, help=f.help)
    if f.kind == "password":
        bantuan = "Kosongkan jika password tidak ingin diubah." if is_edit else f.help
        return st.text_input(lbl, type="password", key=key, help=bantuan)
    if f.kind == "int":
        return st.number_input(
            lbl, value=int(current) if current is not None else None, step=1, format="%d",
            min_value=f.min_value, max_value=f.max_value, key=key, help=f.help,
        )
    if f.kind == "decimal":
        return st.number_input(
            lbl, value=float(current) if current is not None else None, step=0.01, format="%.2f",
            min_value=f.min_value, max_value=f.max_value, key=key, help=f.help,
        )
    if f.kind == "date":
        return st.date_input(
            lbl, value=current, min_value=f.min_value or date(1990, 1, 1),
            max_value=f.max_value or date(2100, 12, 31), key=key, help=f.help,
        )
    if f.kind == "select":
        pairs = _pairs(f)
        values = [v for v, _ in pairs]
        labels = dict(pairs)
        if current is not None and current not in values:
            values.append(current)
            labels[current] = str(current)
        idx = values.index(current) if current in values else None
        return st.selectbox(
            lbl, values, index=idx, key=key, placeholder="Pilih...", help=f.help,
            format_func=lambda v: labels.get(v, str(v)),
        )
    raise ValueError(f"Jenis field tidak dikenal: {f.kind}")


def _clean(f: Field, v):
    if isinstance(v, str):
        v = v.strip()
        return v or None
    if f.kind == "decimal" and v is not None:
        return Decimal(str(round(float(v), 2)))
    return v


# ---------------------------------------------------------------- validasi
def _validate(cfg: CrudConfig, values: dict, record_id, is_edit: bool) -> list:
    errors = []
    for f in cfg.fields:
        if not f.in_form:
            continue
        v = values[f.name]
        if f.kind == "password":
            if v is None and not is_edit:
                errors.append(f"{f.label} wajib diisi.")
            elif v is not None:
                errors += validate_password(v)
            continue
        if f.required and v is None:
            errors.append(f"{f.label} wajib diisi.")
            continue
        if v is None:
            continue
        if f.kind == "phone" and not re.fullmatch(r"[0-9+\-\s()]{6,20}", v):
            errors.append(f"{f.label} tidak valid (6-20 karakter: angka, +, -, spasi, tanda kurung).")
        if f.unique:
            row = fetch_one(
                f"SELECT COUNT(*) AS n FROM {cfg.table} WHERE {f.name} = %s AND {cfg.pk} <> %s",
                (v, record_id or 0),
            )
            if row["n"] > 0:
                errors.append(f"{f.label} '{v}' sudah digunakan.")
    if cfg.validate and not errors:
        errors += cfg.validate(values, record_id)
    return errors


# ---------------------------------------------------------------- simpan / hapus
def _insert(cfg: CrudConfig, values: dict):
    cols = [f.name for f in cfg.fields if f.in_form]
    params = [hash_password(values[c]) if _kind(cfg, c) == "password" else values[c] for c in cols]
    sql = f"INSERT INTO {cfg.table} ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))})"
    return execute(sql, params)[1]


def _update(cfg: CrudConfig, record_id, values: dict):
    cols, params = [], []
    for f in cfg.fields:
        if not f.in_form:
            continue
        v = values[f.name]
        if f.kind == "password":
            if v is None:
                continue
            v = hash_password(v)
        cols.append(f"{f.name} = %s")
        params.append(v)
    params.append(record_id)
    execute(f"UPDATE {cfg.table} SET {', '.join(cols)} WHERE {cfg.pk} = %s", params)


def _kind(cfg: CrudConfig, name: str) -> str:
    return next(f.kind for f in cfg.fields if f.name == name)


def _usage(cfg: CrudConfig, record_id) -> list:
    hasil = []
    for sql, nama in cfg.usage_checks:
        n = fetch_one(sql, (record_id,))["n"]
        if n:
            hasil.append(f"{n} {nama}")
    return hasil


# ---------------------------------------------------------------- tampilan
def _form_fields(cfg, prefix: str, record: Optional[dict]):
    is_edit = record is not None
    values = {}
    for f in cfg.fields:
        if not f.in_form:
            continue
        current = record.get(f.name) if is_edit else None
        values[f.name] = _clean(f, _widget(f, f"{prefix}_{f.name}", current, is_edit))
    return values


def _tab_data(cfg: CrudConfig, df: pd.DataFrame):
    cari = st.text_input("🔍 Cari data", placeholder="Ketik kata kunci...", key=f"{cfg.key}_cari")
    tampil = df.copy()
    if cari.strip():
        mask = tampil.astype(str).apply(lambda col: col.str.contains(cari.strip(), case=False, na=False)).any(axis=1)
        tampil = tampil[mask]
    for col in cfg.date_cols:
        if col in tampil:
            tampil[col] = tampil[col].map(format_tanggal)
    for col, fn in cfg.formatters.items():
        if col in tampil:
            tampil[col] = tampil[col].map(fn)
    tampil = tampil[list(cfg.columns.keys())].rename(columns=cfg.columns)
    st.caption(f"Menampilkan {len(tampil)} dari {len(df)} data")
    if tampil.empty:
        st.info("Belum ada data yang cocok.")
    else:
        st.dataframe(tampil, hide_index=True, width="stretch")


def _tab_tambah(cfg: CrudConfig):
    n = st.session_state.get(f"{cfg.key}_add_n", 0)
    st.caption("Kolom bertanda * wajib diisi.")
    with st.form(f"{cfg.key}_form_add_{n}"):
        values = _form_fields(cfg, f"{cfg.key}_add_{n}", None)
        kirim = st.form_submit_button("💾 Simpan", type="primary")
    if not kirim:
        return
    errors = _validate(cfg, values, None, False)
    if errors:
        for e in errors:
            st.error(e)
        return
    try:
        new_id = _insert(cfg, values)
        if cfg.after_save:
            cfg.after_save(new_id, values)
    except Error as e:
        st.error(friendly_db_error(e))
        return
    st.session_state[f"{cfg.key}_add_n"] = n + 1
    flash(f"Data {cfg.title.lower()} berhasil ditambahkan.")
    st.rerun()


def _pilih(cfg: CrudConfig, df: pd.DataFrame, key: str):
    if df.empty:
        st.info("Belum ada data.")
        return None
    rows = {int(r[cfg.pk]): r for r in df.to_dict("records")}
    pilihan = st.selectbox(
        "Pilih data", list(rows.keys()), key=key, format_func=lambda i: cfg.label_fn(rows[i])
    )
    return pilihan


def _tab_ubah(cfg: CrudConfig, df: pd.DataFrame):
    rid = _pilih(cfg, df, f"{cfg.key}_edit_pick")
    if rid is None:
        return
    record = fetch_one(f"SELECT * FROM {cfg.table} WHERE {cfg.pk} = %s", (rid,))
    if record is None:
        st.warning("Data tidak ditemukan (mungkin sudah dihapus).")
        return
    with st.form(f"{cfg.key}_form_edit_{rid}"):
        values = _form_fields(cfg, f"{cfg.key}_edit_{rid}", record)
        kirim = st.form_submit_button("💾 Simpan Perubahan", type="primary")
    if not kirim:
        return
    errors = _validate(cfg, values, rid, True)
    if errors:
        for e in errors:
            st.error(e)
        return
    try:
        _update(cfg, rid, values)
        if cfg.after_save:
            cfg.after_save(rid, values)
    except Error as e:
        st.error(friendly_db_error(e))
        return
    flash(f"Data {cfg.title.lower()} berhasil diperbarui.")
    st.rerun()


def _tab_hapus(cfg: CrudConfig, df: pd.DataFrame):
    rid = _pilih(cfg, df, f"{cfg.key}_del_pick")
    if rid is None:
        return
    record = fetch_one(f"SELECT * FROM {cfg.table} WHERE {cfg.pk} = %s", (rid,))
    if record is None:
        st.warning("Data tidak ditemukan (mungkin sudah dihapus).")
        return
    nama = cfg.label_fn(record)
    if cfg.can_delete:
        boleh, pesan = cfg.can_delete(record, current_user())
        if not boleh:
            st.error(pesan)
            return
    dipakai = _usage(cfg, rid)
    if dipakai:
        st.error(f"'{nama}' tidak bisa dihapus karena masih dipakai oleh: {', '.join(dipakai)}.")
        return
    st.warning(f"Anda akan menghapus **{nama}**. Tindakan ini tidak dapat dibatalkan.")
    yakin = st.checkbox("Saya yakin ingin menghapus data ini", key=f"{cfg.key}_del_yakin_{rid}")
    if st.button("🗑️ Hapus Data", type="primary", disabled=not yakin, key=f"{cfg.key}_del_btn_{rid}"):
        try:
            execute(f"DELETE FROM {cfg.table} WHERE {cfg.pk} = %s", (rid,))
        except Error as e:
            st.error(friendly_db_error(e))
            return
        flash(f"Data {cfg.title.lower()} berhasil dihapus.")
        st.rerun()


def render_crud(cfg: CrudConfig):
    user = current_user()
    if not can_access(user["role"], cfg.key):
        st.error("🚫 Anda tidak memiliki hak akses ke halaman ini.")
        st.stop()
    boleh_edit = can_edit(user["role"], cfg.key)

    st.title(f"{cfg.icon} {cfg.title}")
    show_flash()
    if cfg.intro:
        st.caption(cfg.intro)

    df = query_df(cfg.list_sql)
    if df.empty:
        df = pd.DataFrame(columns=[cfg.pk] + list(cfg.columns.keys()))

    if not boleh_edit:
        st.info("Anda hanya dapat melihat data pada halaman ini.")
        _tab_data(cfg, df)
        return

    tab_data, tab_tambah, tab_ubah, tab_hapus = st.tabs(["📋 Data", "➕ Tambah", "✏️ Ubah", "🗑️ Hapus"])
    with tab_data:
        _tab_data(cfg, df)
    with tab_tambah:
        _tab_tambah(cfg)
    with tab_ubah:
        _tab_ubah(cfg, df)
    with tab_hapus:
        _tab_hapus(cfg, df)
