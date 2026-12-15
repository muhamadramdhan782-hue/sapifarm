-- SapiFarm Management System - schema (identik dengan ddl_sapi.sql / ERD, 14 tabel)

CREATE DATABASE IF NOT EXISTS db_ternak_sapi_perah
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE db_ternak_sapi_perah;

CREATE TABLE Pengguna (
  id_pengguna   INT AUTO_INCREMENT PRIMARY KEY,
  nama_pengguna VARCHAR(100) NOT NULL,
  username      VARCHAR(50)  NOT NULL UNIQUE,
  password      VARCHAR(255) NOT NULL,
  role          VARCHAR(50)  NOT NULL
) ENGINE=InnoDB;

CREATE TABLE Kandang (
  id_kandang   INT AUTO_INCREMENT PRIMARY KEY,
  nama_kandang VARCHAR(100) NOT NULL,
  kapasitas    INT
) ENGINE=InnoDB;

CREATE TABLE Jenis_Pakan (
  id_pakan   INT AUTO_INCREMENT PRIMARY KEY,
  nama_pakan VARCHAR(100) NOT NULL,
  satuan     VARCHAR(30),
  deskripsi  TEXT
) ENGINE=InnoDB;

CREATE TABLE Ras_Sapi (
  id_ras          INT AUTO_INCREMENT PRIMARY KEY,
  nama_ras        VARCHAR(100) NOT NULL,
  harga_per_liter DECIMAL(15,2),
  volume_susu     DECIMAL(12,2) NOT NULL DEFAULT 0,
  deskripsi       TEXT
) ENGINE=InnoDB;

CREATE TABLE Pabrik_Pelanggan (
  id_pabrik   INT AUTO_INCREMENT PRIMARY KEY,
  nama_pabrik VARCHAR(100) NOT NULL,
  alamat      TEXT,
  no_telepon  VARCHAR(20)
) ENGINE=InnoDB;

CREATE TABLE Sapi (
  id_sapi       INT AUTO_INCREMENT PRIMARY KEY,
  id_ras        INT NOT NULL,
  id_kandang    INT NOT NULL,
  kode_sapi     VARCHAR(50) NOT NULL UNIQUE,
  jenis_kelamin VARCHAR(20),
  tanggal_lahir DATE,
  status_sapi   VARCHAR(50),
  FOREIGN KEY (id_ras)    REFERENCES Ras_Sapi(id_ras),
  FOREIGN KEY (id_kandang) REFERENCES Kandang(id_kandang)
) ENGINE=InnoDB;

CREATE TABLE Pemberian_Pakan (
  id_pemberian INT AUTO_INCREMENT PRIMARY KEY,
  id_kandang   INT NOT NULL,
  id_pakan     INT NOT NULL,
  id_pengguna  INT NOT NULL,
  tanggal      DATE NOT NULL,
  jumlah       DECIMAL(12,2),
  keterangan   TEXT,
  FOREIGN KEY (id_kandang)  REFERENCES Kandang(id_kandang),
  FOREIGN KEY (id_pakan)    REFERENCES Jenis_Pakan(id_pakan),
  FOREIGN KEY (id_pengguna) REFERENCES Pengguna(id_pengguna)
) ENGINE=InnoDB;

CREATE TABLE Pemeriksaan_Kesehatan (
  id_pemeriksaan      INT AUTO_INCREMENT PRIMARY KEY,
  id_sapi             INT NOT NULL,
  id_pengguna         INT NOT NULL,
  tanggal_pemeriksaan DATE NOT NULL,
  diagnosis           TEXT,
  kondisi_sapi        VARCHAR(100),
  catatan             TEXT,
  FOREIGN KEY (id_sapi)     REFERENCES Sapi(id_sapi),
  FOREIGN KEY (id_pengguna) REFERENCES Pengguna(id_pengguna)
) ENGINE=InnoDB;

CREATE TABLE Pengobatan (
  id_pengobatan      INT AUTO_INCREMENT PRIMARY KEY,
  id_pemeriksaan     INT NOT NULL,
  nama_obat          VARCHAR(100) NOT NULL,
  dosis              VARCHAR(100),
  tanggal_pengobatan DATE,
  keterangan         TEXT,
  FOREIGN KEY (id_pemeriksaan) REFERENCES Pemeriksaan_Kesehatan(id_pemeriksaan)
) ENGINE=InnoDB;

CREATE TABLE Vaksinasi (
  id_vaksinasi             INT AUTO_INCREMENT PRIMARY KEY,
  id_sapi                  INT NOT NULL,
  id_pengguna              INT NOT NULL,
  nama_vaksin              VARCHAR(100) NOT NULL,
  tanggal_vaksinasi        DATE NOT NULL,
  dosis                    VARCHAR(100),
  jadwal_vaksin_berikutnya DATE,
  keterangan               TEXT,
  FOREIGN KEY (id_sapi)     REFERENCES Sapi(id_sapi),
  FOREIGN KEY (id_pengguna) REFERENCES Pengguna(id_pengguna)
) ENGINE=InnoDB;

CREATE TABLE Produksi_Susu (
  id_produksi      INT AUTO_INCREMENT PRIMARY KEY,
  id_pengguna      INT NOT NULL,
  tanggal_produksi DATE NOT NULL,
  sesi             VARCHAR(30) NOT NULL,
  FOREIGN KEY (id_pengguna) REFERENCES Pengguna(id_pengguna)
) ENGINE=InnoDB;

CREATE TABLE Detail_Produksi_Susu (
  id_detail_produksi INT AUTO_INCREMENT PRIMARY KEY,
  id_produksi        INT NOT NULL,
  id_ras             INT NOT NULL,
  volume_susu        DECIMAL(12,2) NOT NULL,
  FOREIGN KEY (id_produksi) REFERENCES Produksi_Susu(id_produksi),
  FOREIGN KEY (id_ras)      REFERENCES Ras_Sapi(id_ras)
) ENGINE=InnoDB;

CREATE TABLE Penjualan (
  id_penjualan      INT AUTO_INCREMENT PRIMARY KEY,
  id_pabrik         INT NOT NULL,
  id_pengguna       INT NOT NULL,
  tanggal_penjualan DATE NOT NULL,
  total_harga       DECIMAL(15,2),
  status_penjualan  VARCHAR(50),
  FOREIGN KEY (id_pabrik)   REFERENCES Pabrik_Pelanggan(id_pabrik),
  FOREIGN KEY (id_pengguna) REFERENCES Pengguna(id_pengguna)
) ENGINE=InnoDB;

CREATE TABLE Detail_Penjualan (
  id_detail_penjualan INT AUTO_INCREMENT PRIMARY KEY,
  id_penjualan        INT NOT NULL,
  id_ras              INT NOT NULL,
  volume_liter        DECIMAL(12,2) NOT NULL,
  harga_per_liter     DECIMAL(15,2) NOT NULL,
  subtotal            DECIMAL(15,2),
  FOREIGN KEY (id_penjualan) REFERENCES Penjualan(id_penjualan),
  FOREIGN KEY (id_ras)       REFERENCES Ras_Sapi(id_ras)
) ENGINE=InnoDB;

