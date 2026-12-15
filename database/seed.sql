-- SapiFarm Management System - data dummy (password di-hash bcrypt)
USE db_ternak_sapi_perah;


INSERT INTO Pengguna VALUES
(1,'Budi Santoso','admin','$2b$12$9mFQurWt6F6UwjXdAgORqOSYjQKiYll5lcBiGQh9HMX0905OGII1G','admin'),
(2,'Siti Aminah','peternak1','$2b$12$TyqHQvrCbc125avn1H.kG.92V4HJVy17r0GPunmILnMNMANlCQgw6','peternak'),
(3,'drh. Andi Wijaya','dokter1','$2b$12$qWk0YctWA.Xs98CiKKDat.RS86AuGHV88b5HYuotEBmq4M71.VHXO','dokter_hewan');

INSERT INTO Kandang VALUES
(1,'Kandang A',20),(2,'Kandang B',15),(3,'Kandang C',10);

INSERT INTO Jenis_Pakan VALUES
(1,'Rumput Gajah','kg','Hijauan segar'),
(2,'Konsentrat','kg','Pakan penguat'),
(3,'Ampas Tahu','kg','Pakan tambahan');

INSERT INTO Ras_Sapi VALUES
(1,'Friesian Holstein',7000,60,'Produksi susu tinggi'),
(2,'Jersey',8000,95,'Kadar lemak susu tinggi'),
(3,'Brown Swiss',7500,65,'Tahan iklim panas');

INSERT INTO Pabrik_Pelanggan VALUES
(1,'PT Susu Nusantara','Jl. Industri No. 10, Bogor','0251-123456'),
(2,'PT Dairy Prima','Jl. Raya Lembang No. 5, Bandung','022-654321');

INSERT INTO Sapi VALUES
(1,1,1,'SP-001','betina','2022-03-10','aktif'),
(2,1,1,'SP-002','betina','2021-07-21','aktif'),
(3,2,2,'SP-003','betina','2022-01-15','aktif'),
(4,2,2,'SP-004','betina','2023-02-05','aktif'),
(5,3,3,'SP-005','betina','2021-11-30','aktif'),
(6,1,1,'SP-006','jantan','2022-09-12','aktif');

INSERT INTO Pemberian_Pakan VALUES
(1,1,1,2,'2026-11-25',100.00,'Pagi'),
(2,1,2,2,'2026-11-25',40.00,'Sore'),
(3,2,1,2,'2026-11-26',80.00,'Pagi'),
(4,3,3,2,'2026-11-26',30.00,'Sore');

INSERT INTO Pemeriksaan_Kesehatan VALUES
(1,1,3,'2026-11-24','Mastitis ringan','Sakit','Ambing bengkak'),
(2,3,3,'2026-11-25','Sehat','Baik','Pemeriksaan rutin'),
(3,5,3,'2026-11-26','Demam','Sakit','Suhu tubuh tinggi');

INSERT INTO Pengobatan VALUES
(1,1,'Antibiotik Penisilin','10 ml','2026-11-24','Suntik 3 hari'),
(2,3,'Antipiretik','5 ml','2026-11-26','Sekali sehari');

INSERT INTO Vaksinasi VALUES
(1,1,3,'Vaksin PMK','2026-11-10','2 ml','2027-05-10','Dosis pertama'),
(2,3,3,'Vaksin PMK','2026-11-10','2 ml','2027-05-10',NULL),
(3,5,3,'Vaksin Antraks','2026-11-12','2 ml','2027-11-12',NULL);

INSERT INTO Produksi_Susu VALUES
(1,2,'2026-11-25','pagi'),
(2,2,'2026-11-25','sore'),
(3,2,'2026-11-26','pagi'),
(4,2,'2026-11-26','sore');

INSERT INTO Detail_Produksi_Susu VALUES
(1,1,1,80.00),(2,1,2,40.00),(3,1,3,30.00),
(4,2,1,70.00),(5,2,2,35.00),(6,2,3,25.00),
(7,3,1,85.00),(8,3,2,42.00),(9,3,3,32.00),
(10,4,1,75.00),(11,4,2,38.00),(12,4,3,28.00);

INSERT INTO Penjualan VALUES
(1,1,1,'2026-11-26',1530000,'lunas'),
(2,2,1,'2026-11-27',1075000,'belum lunas');

INSERT INTO Detail_Penjualan VALUES
(1,1,1,150.00,7000,1050000),
(2,1,2,60.00,8000,480000),
(3,2,1,100.00,7000,700000),
(4,2,3,50.00,7500,375000);

-- Cek stok tercatat vs hitungan (harus sama)
SELECT r.nama_ras, r.volume_susu AS stok_tercatat,
       COALESCE(p.total,0) - COALESCE(j.total,0) AS stok_hitung
FROM Ras_Sapi r
LEFT JOIN (SELECT id_ras, SUM(volume_susu) total
           FROM Detail_Produksi_Susu GROUP BY id_ras) p ON p.id_ras = r.id_ras
LEFT JOIN (SELECT id_ras, SUM(volume_liter) total
           FROM Detail_Penjualan GROUP BY id_ras) j ON j.id_ras = r.id_ras;

-- Riwayat sakit dan obat per sapi
SELECT s.kode_sapi, pk.tanggal_pemeriksaan, pk.diagnosis, po.nama_obat, po.dosis
FROM Sapi s
JOIN Pemeriksaan_Kesehatan pk ON pk.id_sapi = s.id_sapi
LEFT JOIN Pengobatan po ON po.id_pemeriksaan = pk.id_pemeriksaan;
