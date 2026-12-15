"""Fungsi validasi input. Setiap fungsi mengembalikan list pesan error (kosong = valid)."""
import re

ROLES = ("admin", "peternak", "dokter_hewan")


def validate_required(nilai, nama_field: str) -> list:
    if nilai is None or (isinstance(nilai, str) and not nilai.strip()):
        return [f"{nama_field} wajib diisi."]
    return []


def validate_username(username: str) -> list:
    errors = validate_required(username, "Username")
    if errors:
        return errors
    username = username.strip()
    if not re.fullmatch(r"[A-Za-z0-9_.]{4,50}", username):
        errors.append("Username 4-50 karakter, hanya huruf, angka, titik, dan underscore.")
    return errors


def validate_password(password: str) -> list:
    errors = validate_required(password, "Password")
    if errors:
        return errors
    if len(password) < 6:
        errors.append("Password minimal 6 karakter.")
    if len(password.encode("utf-8")) > 72:
        errors.append("Password maksimal 72 karakter (batas bcrypt).")
    return errors


def validate_role(role: str) -> list:
    return [] if role in ROLES else ["Role tidak valid."]
