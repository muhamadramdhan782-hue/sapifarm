"""Ekspor laporan ke CSV dan Excel menggunakan Pandas."""
import io
from datetime import datetime

import pandas as pd
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

FORMAT_EXCEL = {
    "tanggal": "DD-MM-YYYY",
    "angka": "#,##0.00",
    "bulat": "#,##0",
    "rupiah": '"Rp" #,##0',
}
HIJAU = "2E7D32"


def to_csv_bytes(df: pd.DataFrame, pemisah: str = ",") -> bytes:
    """CSV dengan BOM UTF-8 agar karakter dan kolom terbaca benar saat dibuka di Excel."""
    return df.to_csv(index=False, sep=pemisah).encode("utf-8-sig")


def to_excel_bytes(df: pd.DataFrame, judul: str, periode: str, dicetak_oleh: str,
                   format_kolom: dict = None, kolom_total: list = None, nama_sheet: str = "Laporan") -> bytes:
    """Excel berformat: judul, periode, header hijau, format angka/tanggal/rupiah, filter, dan baris TOTAL."""
    format_kolom = format_kolom or {}
    kolom_total = [c for c in (kolom_total or []) if c in df.columns]
    nama_sheet = nama_sheet[:31]
    awal = 5  # baris header
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name=nama_sheet, index=False, startrow=awal - 1)
        ws = writer.sheets[nama_sheet]

        ws["A1"] = f"SapiFarm Management System - {judul}"
        ws["A1"].font = Font(bold=True, size=14, color=HIJAU)
        ws["A2"] = f"Periode: {periode}"
        ws["A3"] = f"Dicetak: {datetime.now():%d-%m-%Y %H:%M} oleh {dicetak_oleh}"
        for sel in ("A2", "A3"):
            ws[sel].font = Font(italic=True, color="6D4C41")

        tipis = Side(style="thin", color="BDBDBD")
        for c, nama in enumerate(df.columns, 1):
            sel = ws.cell(row=awal, column=c)
            sel.font = Font(bold=True, color="FFFFFF")
            sel.fill = PatternFill("solid", fgColor=HIJAU)
            sel.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            sel.border = Border(left=tipis, right=tipis, top=tipis, bottom=tipis)

        for r in range(awal + 1, awal + 1 + len(df)):
            for c, nama in enumerate(df.columns, 1):
                sel = ws.cell(row=r, column=c)
                sel.border = Border(left=tipis, right=tipis, top=tipis, bottom=tipis)
                if nama in format_kolom:
                    sel.number_format = FORMAT_EXCEL[format_kolom[nama]]

        if kolom_total and len(df):
            baris = awal + 1 + len(df)
            ws.cell(row=baris, column=1, value="TOTAL").font = Font(bold=True)
            for nama in kolom_total:
                c = list(df.columns).index(nama) + 1
                sel = ws.cell(row=baris, column=c, value=float(df[nama].sum()))
                sel.font = Font(bold=True)
                sel.number_format = FORMAT_EXCEL[format_kolom.get(nama, "angka")]
            for c in range(1, len(df.columns) + 1):
                ws.cell(row=baris, column=c).border = Border(top=Side(style="medium", color=HIJAU))
                ws.cell(row=baris, column=c).fill = PatternFill("solid", fgColor="F1F8E9")

        def teks(nama, v):  # perkiraan teks yang tampil di sel (setelah format angka)
            jenis = format_kolom.get(nama)
            if jenis == "rupiah" and pd.notna(v): return f"Rp {v:,.0f}"
            if jenis == "angka" and pd.notna(v): return f"{v:,.2f}"
            if jenis == "bulat" and pd.notna(v): return f"{v:,.0f}"
            if jenis == "tanggal": return "00-00-0000"
            return str(v)

        for c, nama in enumerate(df.columns, 1):
            panjang = [len(str(nama))] + [len(teks(nama, v)) for v in df[nama].head(300) if pd.notna(v)]
            if nama in kolom_total and len(df):
                panjang.append(len(teks(nama, df[nama].sum())) + 2)  # baris TOTAL dicetak tebal
            ws.column_dimensions[get_column_letter(c)].width = min(max(max(panjang) + 3, 12), 60)
        ws.freeze_panes = ws.cell(row=awal + 1, column=1)
        ws.page_setup.orientation = "landscape"      # cetak mendatar dan muat satu halaman lebar
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        if len(df):
            ws.auto_filter.ref = f"A{awal}:{get_column_letter(len(df.columns))}{awal + len(df)}"
    return buf.getvalue()
