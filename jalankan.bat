@echo off
chcp 65001 >nul
cd /d "%~dp0"
title SapiFarm Management System
if not exist venv\Scripts\activate.bat (
    echo venv belum ada. Jalankan pasang_pertama_kali.bat terlebih dahulu.
    pause
    exit /b 1
)
call venv\Scripts\activate.bat
echo ============================================================
echo  SapiFarm berjalan di http://localhost:8501
echo  Biarkan jendela ini tetap terbuka. Tutup jendela untuk berhenti.
echo ============================================================
streamlit run app.py
pause
