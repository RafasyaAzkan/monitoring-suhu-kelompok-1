# Revisi batch periodik dan panduan demonstrasi

## Perubahan yang dapat dibuktikan

Pada versi awal, setiap jadwal memeriksa ulang isi CSV. Jika berkasnya identik, tidak ada pembaruan harian. Selain itu, kueri harian menyaring sumber sehingga hanya data CSV yang ikut direkap. Tabel pengukuran valid sebenarnya sudah ada. Revisi ini menghubungkan tabel tersebut ke pekerjaan periodik dan memperlihatkan hasilnya di dashboard.

| Tahap | Perilaku versi revisi | Lokasi kode |
|---|---|---|
| Impor awal | Apabila belum ada impor berhasil, masukkan CSV dan simpan identitasnya sekali. | [workflow.py](../monitoring/workflow.py), fungsi `_import_history` dan `_load` |
| Ingest sensor | Server menerima JSON, mencatat pesan mentah, memvalidasi dan menormalisasi suhu ke Celsius serta waktu ke WIB. | [service.py](../monitoring/service.py) dan [pipeline.py](../monitoring/pipeline.py) |
| Validasi | Hanya pengukuran sah dengan ID unik masuk ke `measurements`. Duplikat dan data cacat menyimpan status dan alasan di `raw_events`. | `store_event` dan `normalize` |
| Stream | Pengukuran sensor yang valid langsung memperbarui menit pengamatannya. | `update_minute` |
| Batch | Baca baris baru setelah `last_raw_id`, cocokkan status dengan hasil validasi, lalu hitung ulang tanggal yang menerima pengukuran valid. | `refresh_daily_batch` dan `refresh_day` |
| Penyimpanan | Rekap, posisi terakhir, status berhasil dan pemulihan notifikasi disimpan dalam satu transaksi SQLite. | [schema.sql](../monitoring/schema.sql) dan `_load` |
| Penyajian | API membaca rekap dan membedakan jumlah CSV, sensor, sampel yang sudah direkap serta yang masih menunggu. | `dashboard` dan [app.js](../monitoring/web/app.js) |

## Demonstrasi langsung

Jalankan dari folder proyek pada PowerShell dengan Python 3.11 atau lebih baru.

```powershell
py -3 -m tests.demo_revisi
```

Buka alamat lokal yang tercetak di terminal. Port dipilih otomatis. Demo memakai server HTTP, pipeline, database SQLite sementara, dan dashboard sebenarnya. Tekan Enter di **terminal** setelah menjelaskan setiap tahap. Beri waktu hingga dua detik agar dashboard menyegarkan data. Folder sementara dibersihkan saat demo ditutup. Folder `runtime` utama tetap utuh.

| Tahap | Yang diperlihatkan | Hasil yang diharapkan |
|---|---|---|
| 1 | Contoh CSV di terminal dan tujuh tanggal di dashboard | 676 baris, 672 valid, 1 duplikat dan 3 ditolak |
| 2 | CSV dipindah otomatis. Perlihatkan hasil POST, log, grafik dan tabel Kualitas data. | 77,0 °F menjadi 25 °C. Enam valid menunggu, satu duplikat dan 99 °C dikecualikan. Permintaan tanpa token mendapat HTTP 401. |
| 3 | Perlihatkan jumlah sampel dan rata-rata hari ini setelah batch manual | 678 direkap, 0 menunggu. Enam pengukuran 25–30 °C menghasilkan rata-rata 27,5 °C. |
| 4 | Perhatikan status Retry, Gagal dan notifikasi. Gangguan penulisan sengaja disimulasikan pada database uji. | Setelah tiga percobaan, 678 tetap direkap dan satu pengukuran 24 °C menunggu. |
| 5 | Gangguan dilepas, batch dipicu kembali | 679 direkap, 0 menunggu. Tujuh sampel hari ini rata-rata 27 °C. Notifikasi pulih. |
| 6 | Jalankan ulang tanpa data baru | Tetap 679, tidak ada sampel ganda. |

Demo terpandu mengirim contoh secara berurutan dan memicu batch manual melalui API agar presenter bisa berhenti di tiap tahap. Interval terjadwal selama demo terpandu disetel satu jam. Untuk memperlihatkan **penjadwalan otomatis**, jalankan juga mode normal berikut.

```powershell
py -3 run.py demo
```

Buka http://127.0.0.1:8000/ lalu amati satu siklus. Angka **menunggu batch** bertambah setiap kali sensor mengirim pembacaan valid. Setelah kira-kira satu menit, cari pemicu **Jadwal** pada Workflow batch. Bandingkan jumlah sampel sebelum dan sesudahnya. Pesan yang tiba persis sesudah transaksi dapat langsung menambah antrean berikutnya. Untuk latihan cepat gunakan `py -3 run.py demo --stream-interval 2 --batch-interval 12`.

## Menunjukkan penyimpanan di laptop

Ketika mode normal berjalan, gunakan terminal kedua di folder yang sama. Perintah hanya membaca database.

```powershell
py -3 -c "import sqlite3 as s; c=s.connect('file:runtime/suhu.sqlite3?mode=ro',uri=True); print(c.execute('SELECT source,outcome,count(*) FROM raw_events GROUP BY source,outcome').fetchall()); print(c.execute('SELECT source,count(*) FROM measurements GROUP BY source').fetchall()); print(c.execute('SELECT date_wib,samples,round(avg_c,2),min_c,max_c FROM daily_summary ORDER BY date_wib DESC LIMIT 3').fetchall()); print(c.execute('SELECT last_raw_id,run_id FROM batch_progress').fetchall())"
Get-Content .\runtime\pipeline.log -Tail 12
```

## Bukti yang dapat diperiksa

- [Eksekusi jadwal 60 detik dan restart](../bukti/jadwal_60_detik.json)
- [Enam tahap demonstrasi dan pemulihan](../bukti/uji_demo.json)
- [Hasil uji fungsional](../bukti/uji_fungsional.txt)
- [Pengukuran 120 pesan berurutan](../bukti/hasil_pengujian.json)
