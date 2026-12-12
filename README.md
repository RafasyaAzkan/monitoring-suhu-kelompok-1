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

Mode `demo` membuat CSV untuk tujuh hari penuh sebelum hari ini jika CSV belum tersedia, memulai workflow batch, lalu mengirim JSON setiap 10 detik ke API lokal. Ringkasan harian segera muncul setelah batch pertama. Grafik menerima titik pertama ketika pembacaan streaming valid masuk. Titik berikutnya muncul setelah menit WIB berganti.

Jika port 8000 dipakai, jalankan `py -3 run.py demo --port 8010` dan buka alamat yang dicetak di terminal. Gunakan port yang sama untuk perintah `quality`, `batch`, dan `simulate`.

## Skenario demo

1. Tunjukkan **Riwayat harian** dan run awal **Berhasil**. File bawaan hasil generator berisi 676 baris. Ada 672 pengukuran valid, satu duplikat, dan tiga baris tidak valid.
2. Tunjukkan **Suhu terbaru** dan **Suhu per menit**. Saat menit berganti, nilai masuk ke jendela berikutnya. Dashboard membaca data hasil pipeline setiap dua detik.
3. Buka terminal kedua di direktori yang sama. Jalankan `py -3 run.py quality` dan lihat tabel **Kualitas data**. Input `77,0 F` menjadi 25 °C. Pesan yang dikirim ulang tercatat sebagai duplikat. Suhu kosong dan 99 °C tercatat sebagai ditolak.
4. Untuk menguji kegagalan, gunakan riwayat hasil generator. Di terminal kedua, geser nama file sementara dan antrekan batch manual.

   ```powershell
   Rename-Item .\runtime\histori.csv histori.simpan.csv
   py -3 run.py batch
   ```

   Perhatikan status **Retry**, **Gagal**, dan notifikasi di panel **Workflow batch**. Setelah status gagal terlihat, kembalikan sumber dan antrekan batch.

   ```powershell
   Rename-Item .\runtime\histori.simpan.csv histori.csv
   py -3 run.py batch
   ```

   Status run menjadi **Berhasil** dan notifikasi terdahulu diberi waktu pemulihan. Periksa `runtime/pipeline.log` untuk jumlah percobaan dan hasil setiap batch.

## Arsitektur

```mermaid
flowchart TD
    CSV[CSV historis] --> B[Workflow batch terjadwal]
    S[Simulator suhu] --> H[API penerima streaming]
    B --> R[Data mentah SQLite]
    H --> R
    R --> V[Validasi dan normalisasi]
    V --> M[Pembacaan valid SQLite]
    M --> D[Ringkasan harian batch]
    M --> J[Jendela satu menit stream]
    D --> A[API baca dan dashboard]
    J --> A
```

| Komponen | Cara kerja |
|---|---|
| Sumber batch | CSV UTF-8 berisi lima kolom. Generator menyimpan satu pembacaan tiap 15 menit untuk tujuh hari sebelum demo. `data/contoh.csv` menyediakan dataset kecil untuk pengujian. |
| Sumber stream | Simulator mengirim satu POST JSON per pembacaan ke `127.0.0.1`; interval normal 10 detik. Pemrosesan terjadi saat setiap pesan masuk. Pengiriman ulang memakai ID pesan yang sama. |
| Penyimpanan | SQLite dalam mode WAL. `raw_events` menyimpan input dan hasil audit. `measurements` menyimpan nilai valid dan dinormalisasi. Ringkasan batch dan stream memiliki tabel masing-masing. |
| Transformasi | Validasi struktur, ID, ruang, waktu ber-offset, suhu, dan satuan. Angka desimal dengan koma diterima dan Fahrenheit diubah ke Celsius. Rentang simulasi 0–60 °C dan ruang `R01`. |
| Agregasi | Batch menghitung jumlah, rata-rata, minimum, dan maksimum per hari WIB. Stream menghitung statistik pada interval menit WIB berdasarkan waktu observasi. Pesan valid yang datang terlambat memperbarui menit terkait. |
| Orkestrasi | Startup mengeksekusi batch awal. Scheduler memulai batch berikutnya setelah interval terkonfigurasi. Setiap run mempunyai status dan jumlah percobaan. Percobaan yang habis memicu notifikasi di dashboard. |
| Pengamatan | Dashboard menampilkan perhitungan suhu, jumlah input/valid/ditolak, rata-rata latensi pemrosesan 60 pesan stream terakhir, riwayat workflow, dan notifikasi. Log lokal berotasi sampai dua arsip. |

Data batch dimuat ke staging mentah sebelum divalidasi. Ringkasan harian dibangun dari pembacaan valid. Pada stream, penyimpanan mentah, validasi, serta pembaruan ringkasan terjadi dalam satu transaksi per pesan. Batch memakai transaksi per versi file. Jika file gagal diparse, transaksi dibatalkan dan scheduler mencoba kembali.

ID `event_id` unik pada data olahan. Pengulangan input tetap terlihat sebagai catatan audit bila diterima sebagai pesan baru. Hash SHA-256 mencegah pembacaan ulang file batch yang identik. File batch yang diperbarui boleh memuat ID lama dan ID baru. Untuk menambah pembacaan gunakan ID baru.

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

Pada VM cloud satu host, direktori data dapat ditempatkan di volume persisten. Gunakan server aplikasi produksi dan reverse proxy HTTPS dengan akses terautentikasi untuk dashboard. Jika jumlah sensor dan penulis bertambah, PostgreSQL dapat menggantikan database file, broker dapat menerima aliran sensor, dan workflow batch dapat dipindahkan ke scheduler terpisah. Isi PDF dengan URL repo setelah unggahan dan pastikan dosen memiliki akses selama penilaian.

## Tim dan kontribusi

Kelompok 1, Pemrosesan dan Infrastruktur Data Kelas A.

| Anggota | NIM | Komponen |
|---|---|---|
| Achmad Roychanul Arifin | 245150300111045 | Akuisisi data dan streaming |
| Alviano Keenan Putra Renardi | 245150307111024 | Penyimpanan dan kualitas data |
| Rafasya Azka Nurfadhilah | 245150307111031 | Orkestrasi dan integrasi |
| Alexa Alfito Dealova | 245150307111033 | Serving, dashboard, dan evaluasi |

Rincian setiap anggota ada di [`docs/kontribusi/`](docs/kontribusi/README.md). Alur kerja Git ada di [`CONTRIBUTING.md`](CONTRIBUTING.md). Diagram arsitektur: [`docs/arsitektur.png`](docs/arsitektur.png).
