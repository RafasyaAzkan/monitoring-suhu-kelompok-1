# Monitoring suhu ruangan

Proyek akhir Pemrosesan dan Infrastruktur Data. Pipeline mengolah pembacaan sensor sintetis di satu ruangan. Pengguna dapat melihat suhu terbaru, perubahan per menit, dan ringkasan historis dalam WIB.

## Jalankan di Windows

1. Ekstrak ZIP dan buka PowerShell di folder yang memuat `run.py`.
2. Pastikan `py -3 --version` menunjukkan Python 3.11 atau lebih baru.
3. Jalankan perintah di bawah dan buka <http://127.0.0.1:8000/> di browser.

```powershell
py -3 run.py demo
```

Di Linux atau macOS, gunakan `python3 run.py demo`. Semua komponen berjalan dengan pustaka standar Python. Biarkan terminal terbuka. Tekan Ctrl+C untuk mengakhiri demo.

Mode `demo` membuat riwayat tujuh hari jika database belum pernah mengimpor CSV dan berkasnya belum ada. Setelah impor berhasil, sensor simulasi tetap mengirim JSON setiap 10 detik. Batch berikutnya memperbarui ringkasan harian dari **pengukuran yang tersimpan di SQLite**. CSV boleh dipindahkan setelah impor berhasil.

Jika port 8000 dipakai, jalankan `py -3 run.py demo --port 8010` dan gunakan port yang sama untuk perintah `quality`, `batch`, dan `simulate`. Gunakan satu server per direktori data. Versi ini mengenali database lama dan memasukkan pengukuran sensor terdahulu ke dalam rekap pada batch pertama. Data lama tidak perlu dihapus.

## Bagaimana membuktikan revisinya?

1. Pada mode biasa, lihat **Pembacaan valid** dan **Riwayat harian**. Jumlah pengukuran yang menunggu batch dapat bertambah sementara grafik menit langsung diperbarui.
2. Setelah sekitar 60 detik, cari pemicu **Jadwal** pada **Workflow batch**. Perhatikan pertambahan sampel hari ini. Tabel **Kualitas data** menampilkan asal, waktu pengamatan valid, status, alasan dan keikutsertaan dalam rekap.
3. Untuk memicu batch segera, jalankan `py -3 run.py batch` dari terminal kedua. `py -3 run.py quality` mengirim kasus Fahrenheit, duplikat, suhu kosong dan suhu di luar rentang.
4. Untuk demonstrasi kegagalan dan pemulihan, jalankan demo terpandu berikut di direktori proyek. Buka URL yang dicetak, lalu tekan Enter di terminal saat siap lanjut.

```powershell
py -3 -m tests.demo_revisi
```

Demo terpandu memakai port dan database sementara tersendiri. Jalur manual mempertahankan setiap tahap agar bisa dijelaskan. Enam nilai valid menambah rekap dari 672 ke 678, satu penulisan ditunda oleh kegagalan uji, lalu pemulihan menaikkan jumlah ke 679. Pengulangan tanpa data baru mempertahankan 679.

**[Panduan demonstrasi, penjelasan revisi, dan bukti uji](docs/REVISI.md)**

## Arsitektur

![Alur impor awal, streaming, rekap SQLite, dan dashboard](docs/arsitektur.png)

| Komponen | Cara kerja |
|---|---|
| Impor historis | CSV UTF-8 berisi 676 baris data simulasi, termasuk 672 pengukuran valid dengan interval 15 menit selama tujuh hari sebelum demo, satu duplikat dan tiga baris tidak valid. `batch_files` menandai bahwa impor awal sudah berhasil. |
| Stream | Simulator mengirim satu POST JSON per pembacaan. Server mencatat pesan asli dan memvalidasi data. Hanya pengukuran sensor yang valid dan unik memperbarui `minute_summary`. |
| Penyimpanan | `runtime/suhu.sqlite3` dalam mode WAL. `raw_events` menyimpan masukan, status dan alasan. `measurements` menyimpan pengukuran valid dengan `event_id` unik, sumber dan waktu pengamatan. |
| Transformasi | Server memeriksa struktur, ID, ruang R01, waktu berzona, suhu serta satuan. Suhu diubah ke Celsius dengan rentang 0–60 °C, waktu ke WIB. |
| Batch SQLite | Periksa audit setelah `batch_progress.last_raw_id`. Cocokkan hasil validasi dengan pengukuran, kecualikan duplikat dan data invalid. Untuk setiap tanggal terdampak, hitung ulang jumlah, rata-rata, minimum dan maksimum dari semua pengukuran valid CSV dan sensor. Simpan hasil di `daily_summary`. |
| Orkestrasi | Pada startup, jadwal atau pemicu manual, workflow mengimpor CSV hanya jika belum pernah berhasil. Setiap batch memeriksa data SQLite baru dan mencatat hasilnya. Kegagalan dicoba ulang, lalu diberi notifikasi jika tiga percobaan habis. |
| Pemantauan | Dashboard memperbarui tampilan setiap dua detik. Grafik memakai 30 menit observasi terbaru yang memiliki data, tabel harian menampilkan 14 tanggal terbaru, dan total rekap mencakup seluruh tanggal. Log berotasi dengan dua arsip. |

Batch memperbarui rekap dan posisi terakhir dalam satu transaksi. Jika commit gagal, keduanya tetap pada keadaan sebelumnya. Urutan `raw_id` menangkap pengiriman yang terlambat. Tanggal WIB hasil konversi waktu pengamatan menentukan rekap yang berubah. Seluruh pengukuran untuk tanggal itu dihitung ulang sehingga eksekusi berikutnya tidak menggandakan data. Isi CSV yang diganti setelah impor diabaikan. Gunakan direktori baru melalui `--data-dir runtime/latihan` untuk mencoba histori lain.

### Kontrak data

```json
{
  "event_id": "contoh-001",
  "room_id": "R01",
  "observed_at": "2026-12-01T13:20:09+07:00",
  "temperature": "26,4",
  "unit": "C"
}
```

Waktu observasi dinormalisasi ke WIB. Data tanpa zona waktu, suhu kosong, JSON rusak, satuan lain, serta suhu di luar rentang disimpan sebagai baris tidak valid ketika payload dapat diterima API. Kendali ukuran 16 KiB dan validasi UTF-8 berlaku sebelum penyimpanan payload API. CSV menyimpan nilai sel asal, termasuk satuan dan format desimal, dalam representasi JSON di tabel mentah. File CSV asal tetap bisa diperiksa di folder runtime.

## Konfigurasi dan akses

Lihat `config.toml` untuk lokasi data, port, interval 60 detik untuk batch, interval 10 detik untuk stream, serta tiga percobaan dengan jeda dua detik. Interval batch dihitung sejak run sebelumnya selesai. Angka demo bisa diubah melalui opsi CLI. `--data-dir` membantu membuat database terpisah untuk percobaan baru.

| Endpoint | Akses lokal | Kegunaan |
|---|---|---|
| `GET /` | Browser | Dashboard |
| `GET /api/health` | Baca | Status layanan dan akses baca database |
| `GET /api/dashboard` | Baca | Ringkasan, metrik, workflow, dan audit input terakhir |
| `POST /api/readings` | Token Bearer | Menerima data streaming, dengan hasil audit HTTP 201 |
| `POST /api/batch/run` | Token Bearer | Mengantrikan batch manual, dengan respons HTTP 202 |

API berjalan pada loopback `127.0.0.1`. Dashboard memakai koneksi read-only, penulisan SQL menggunakan parameter. Token dibuat otomatis ke `runtime/api.token` dan dibaca oleh CLI. Variabel `PID_API_TOKEN` dapat dipakai pada server dan pengirim dengan nilai yang sama. `.gitignore` mengecualikan token dan database runtime. Gunakan satu server per direktori data.

Untuk melihat layanan secara terpisah, jalankan `py -3 run.py generate`, lalu `py -3 run.py serve`. Jalankan `py -3 run.py simulate` di terminal lain. Untuk menggunakan data contoh, salin `data/contoh.csv` ke `runtime/histori.csv` sebelum memulai layanan pada direktori data baru.

## Pengujian

Di direktori proyek, jalankan perintah berikut. Unit dan integrasi memakai database temporer serta port lokal bebas. Ukuran benchmark berasal dari 120 permintaan berurutan pada satu mesin.

```powershell
py -3 -m unittest discover -s tests -v
py -3 -m tests.measure
py -3 -m tests.demo_revisi --auto
```

Benchmark mengukur waktu dari pengiriman HTTP sampai respons commit diterima, serta laju permintaan berurutan. Latensi pada dashboard mengukur pemrosesan internal dan dirata-ratakan dari 60 pesan terakhir. Waktu polling browser di luar kedua ukuran ini.

## Struktur source code

| Lokasi | Isi |
|---|---|
| `run.py`, `config.toml` | Entry point CLI dan konfigurasi default |
| `monitoring/simulator.py` | Generator histori dan pengirim HTTP |
| `monitoring/pipeline.py` | Aturan kualitas dan agregasi |
| `monitoring/storage.py`, `monitoring/schema.sql` | Penyimpanan, transaksi, dan DDL |
| `monitoring/workflow.py` | Penjadwalan, retry, serta notifikasi |
| `monitoring/service.py`, `monitoring/web/` | API lokal dan dashboard |
| `data/`, `tests/`, `bukti/` | Contoh data, pengujian, dan hasil verifikasi |

## Deployment dan pengembangan

Layanan membutuhkan Python 3.11+, browser dengan dukungan JavaScript modern, port lokal bebas, dan disk yang dapat ditulis. Satu sensor pada interval 10 detik menghasilkan sekitar 8.640 pesan sehari. SQLite cocok dengan pemrosesan satu host dan penulisan ringan. Jika proyek dioperasikan berbulan-bulan, pertimbangkan retensi data mentah dan arsip log.

Pada VM cloud satu host, direktori data dapat ditempatkan di volume persisten. Gunakan server aplikasi produksi dan reverse proxy HTTPS dengan akses terautentikasi untuk dashboard. Jika jumlah sensor dan penulis bertambah, PostgreSQL dapat menggantikan database file, broker dapat menerima aliran sensor, dan workflow batch dapat dipindahkan ke scheduler terpisah.

## Tim dan kontribusi

Kelompok 1, Pemrosesan dan Infrastruktur Data Kelas A.

| Anggota | NIM | Komponen |
|---|---|---|
| Achmad Roychanul Arifin | 245150300111045 | Akuisisi data dan streaming |
| Alviano Keenan Putra Renardi | 245150307111024 | Penyimpanan dan kualitas data |
| Rafasya Azka Nurfadhilah | 245150307111031 | Orkestrasi dan integrasi |
| Alexa Alfito Dealova | 245150307111033 | Serving, dashboard, dan evaluasi |

Rincian setiap anggota ada di [`docs/kontribusi/`](docs/kontribusi/README.md). Alur kerja Git ada di [`CONTRIBUTING.md`](CONTRIBUTING.md).
