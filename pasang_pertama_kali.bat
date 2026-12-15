@echo off
chcp 65001 >nul
cd /d "%~dp0"
title SapiFarm - Pemasangan pertama kali
echo ============================================================
echo  SapiFarm - pemasangan pertama kali
echo ============================================================
where python >nul 2>&1
if errorlevel 1 (
    echo Python belum terpasang atau belum masuk PATH.
    echo Pasang Python dari python.org dan centang Add python.exe to PATH.
    pause
    exit /b 1
)
if not exist venv\Scripts\activate.bat (
    echo [1/3] Membuat lingkungan virtual...
    python -m venv venv
)
call venv\Scripts\activate.bat
echo [2/3] Memasang library, mohon tunggu...
python -m pip install -r requirements.txt
if errorlevel 1 (
    echo Pemasangan library gagal. Periksa koneksi internet lalu coba lagi.
    pause
    exit /b 1
)
echo [3/3] Membuat database...
python setup_db.py
echo.
echo Selesai. Jalankan aplikasi dengan klik dua kali jalankan.bat
pause
