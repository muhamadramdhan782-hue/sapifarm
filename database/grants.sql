-- SapiFarm Management System - DCL (versi perbaikan)
-- Role aplikasi (admin / peternak / dokter_hewan) dijaga di level aplikasi.
-- Aplikasi memakai satu akun MySQL (sapifarm_app) karena stok susu diubah
-- oleh aplikasi dalam satu transaksi.

CREATE USER IF NOT EXISTS 'sapifarm_app'@'localhost' IDENTIFIED BY 'SapiFarm#123';
GRANT SELECT, INSERT, UPDATE, DELETE ON db_ternak_sapi_perah.* TO 'sapifarm_app'@'localhost';

CREATE USER IF NOT EXISTS 'admin_farm'@'localhost'    IDENTIFIED BY 'Admin#123';
CREATE USER IF NOT EXISTS 'peternak_farm'@'localhost' IDENTIFIED BY 'Peternak#123';
CREATE USER IF NOT EXISTS 'dokter_farm'@'localhost'   IDENTIFIED BY 'Dokter#123';

-- Admin: semua hak
GRANT ALL PRIVILEGES ON db_ternak_sapi_perah.* TO 'admin_farm'@'localhost';

-- Peternak: lihat master, catat pakan dan produksi susu (tanpa akses penjualan)
GRANT SELECT ON db_ternak_sapi_perah.Kandang     TO 'peternak_farm'@'localhost';
GRANT SELECT ON db_ternak_sapi_perah.Sapi        TO 'peternak_farm'@'localhost';
GRANT SELECT ON db_ternak_sapi_perah.Jenis_Pakan TO 'peternak_farm'@'localhost';
GRANT SELECT, UPDATE ON db_ternak_sapi_perah.Ras_Sapi TO 'peternak_farm'@'localhost';
GRANT SELECT, INSERT, UPDATE ON db_ternak_sapi_perah.Pemberian_Pakan      TO 'peternak_farm'@'localhost';
GRANT SELECT, INSERT, UPDATE ON db_ternak_sapi_perah.Produksi_Susu        TO 'peternak_farm'@'localhost';
GRANT SELECT, INSERT, UPDATE ON db_ternak_sapi_perah.Detail_Produksi_Susu TO 'peternak_farm'@'localhost';

-- Dokter hewan: lihat sapi dan kandang, kelola data kesehatan
GRANT SELECT ON db_ternak_sapi_perah.Sapi    TO 'dokter_farm'@'localhost';
GRANT SELECT ON db_ternak_sapi_perah.Kandang TO 'dokter_farm'@'localhost';
GRANT SELECT, INSERT, UPDATE ON db_ternak_sapi_perah.Pemeriksaan_Kesehatan TO 'dokter_farm'@'localhost';
GRANT SELECT, INSERT, UPDATE ON db_ternak_sapi_perah.Pengobatan            TO 'dokter_farm'@'localhost';
GRANT SELECT, INSERT, UPDATE ON db_ternak_sapi_perah.Vaksinasi             TO 'dokter_farm'@'localhost';

FLUSH PRIVILEGES;

SHOW GRANTS FOR 'peternak_farm'@'localhost';
