# SapiFarm Management System

Aplikasi web untuk mengelola peternakan sapi perah: data sapi dan kandang, pemberian pakan, produksi susu,
kesehatan sapi, penjualan ke pabrik, serta laporan yang dapat diekspor ke Excel/CSV.

**Teknologi:** Python, Streamlit, MySQL, Pandas, Bcrypt.

## Fitur
| Modul | Isi |
|---|---|
| Login & pengguna | Login, logout, registrasi/penambahan pengguna, password bcrypt, 3 role (admin, peternak, dokter hewan) |
| Dashboard | Kartu statistik, grafik produksi dan penjualan, ringkasan aktivitas, peringatan sapi sakit dan vaksin |
| Data master | CRUD pengguna, kandang, jenis pakan, pabrik pelanggan, ras sapi, sapi |
| Pemberian pakan | Catat dan riwayat pemberian pakan per kandang |
| Produksi susu | Catat per sesi dan ras, stok otomatis, laporan harian/mingguan/bulanan |
| Penjualan susu | Subtotal dan total otomatis, status pembayaran, stok berkurang otomatis, pembatalan |
| Kesehatan sapi | Pemeriksaan, pengobatan, vaksinasi dengan jadwal berikutnya, riwayat per sapi |
| Laporan | 6 laporan dengan filter tanggal, ekspor Excel dan CSV |

## Hak akses
| Menu | Admin | Peternak | Dokter hewan |
|---|---|---|---|
| Dashboard, Laporan | semua laporan | produksi, pakan | kesehatan, vaksinasi, pengobatan |
| Pengguna, Jenis Pakan, Pabrik Pelanggan | CRUD | - | - |
| Kandang, Ras Sapi, Data Sapi | CRUD | lihat | lihat |
| Pemberian Pakan, Produksi Susu | ya | ya | - |
| Kesehatan Sapi | ya | - | ya |
| Penjualan Susu | ya | - | - |

## Kebutuhan
1. **Python 3.10 atau lebih baru** dari python.org. Saat instalasi centang **Add python.exe to PATH**.
2. **MySQL 8** yang berjalan. Cara termudah: **Laragon** (klik *Start All*).
3. Koneksi internet hanya untuk memasang library (sekali saja).

## Instalasi (cara cepat, Windows)
1. Ekstrak folder project, misalnya ke `C:\sapifarm` (hindari nama folder dengan spasi).
2. Pastikan MySQL menyala (Laragon: **Start All**).
3. Klik dua kali **`pasang_pertama_kali.bat`**. Skrip akan membuat lingkungan virtual, memasang library,
   lalu menjalankan `setup_db.py` yang menanyakan alamat server, port, dan akun admin MySQL
   (Laragon: user `root`, password kosong).
4. Setelah muncul **BERHASIL: 14 tabel, 3 pengguna, 6 sapi**, jalankan aplikasi dengan klik dua kali **`jalankan.bat`**.
5. Buka **http://localhost:8501** di browser.

## Instalasi (manual, lewat terminal)
```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python setup_db.py
streamlit run app.py
```
Jika PowerShell menolak mengaktifkan venv (*running scripts is disabled*), jalankan sekali:
`Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned`

### Membuat database manual (alternatif, lewat MySQL Workbench)
Jalankan berurutan: `database/schema.sql`, `database/seed.sql`, `database/grants.sql`.
Lalu salin `.env.example` menjadi `.env` dan sesuaikan `DB_PORT`.

## Akun uji coba
| Username | Password | Role |
|---|---|---|
| admin | admin123 | admin |
| peternak1 | peternak123 | peternak |
| dokter1 | dokter123 | dokter hewan |

## Menjalankan lagi di lain waktu
Nyalakan MySQL (Laragon: Start All), lalu klik dua kali `jalankan.bat`. Data tersimpan di MySQL dan tidak hilang
saat laptop dimatikan. Jendela hitam `jalankan.bat` harus tetap terbuka selama aplikasi dipakai.

## Masalah umum
| Pesan | Penyebab dan solusi |
|---|---|
| *Server MySQL tidak dapat dihubungi* | MySQL belum menyala (Laragon: Start All) atau `DB_PORT` di `.env` salah. |
| *Username atau password MySQL salah* | Akun aplikasi belum dibuat. Jalankan `python setup_db.py` lagi. Jika ada dua server MySQL (port 3306 dan 3307), pilih port tempat database dibuat. |
| *Database belum ada* | Jalankan `python setup_db.py`. |
| *python is not recognized* | Python belum masuk PATH. Pasang ulang dan centang Add python.exe to PATH. |
| Kotak Windows Firewall muncul | Klik **Cancel**. Aplikasi hanya dibuka di komputer sendiri. |
| CSV terbuka dalam satu kolom di Excel | Pilih pemisah **Titik koma** saat mengunduh, atau pakai Excel (.xlsx). |

## Struktur folder
```
sapifarm/
├── app.py                  file utama: login, sidebar, routing per role
├── setup_db.py             membuat database + data dummy + akun aplikasi
├── jalankan.bat            menjalankan aplikasi (klik dua kali)
├── pasang_pertama_kali.bat pemasangan awal (venv, library, database)
├── requirements.txt
├── .env.example            contoh konfigurasi koneksi database
├── database/               connection.py, schema.sql, seed.sql, grants.sql
├── auth/                   auth.py (bcrypt, login), permissions.py (hak akses), login_page.py
├── views/                  satu file per halaman (dashboard, kandang, sapi, produksi, penjualan, ...)
└── utils/                  crud.py, stok.py, export.py, helpers.py, validators.py, style.py
```

## Keamanan
- Password disimpan sebagai hash **bcrypt**; login dikunci 30 detik setelah 5 kali gagal.
- Semua query memakai **parameter** (anti SQL injection); teks pengguna di-escape saat ditampilkan.
- Hak akses dicek di menu dan di dalam setiap halaman.
- Stok susu diubah dalam **transaksi database** dengan penguncian baris, sehingga aman dari transaksi serentak.
