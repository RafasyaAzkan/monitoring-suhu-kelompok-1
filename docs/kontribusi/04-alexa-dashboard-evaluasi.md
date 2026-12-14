# Kontribusi: Alexa Alfito Dealova (245150307111033)

**Peran:** Serving, dashboard, dan evaluasi
**Ketentuan tugas:** F. Data Serving and Visualization, sebagian H (monitoring), Pengujian dan Evaluasi

## Berkas

| Berkas | Isi |
|---|---|
| `monitoring/service.py` | `PipelineServer`, `Handler` (`do_GET`, `do_POST`), `dashboard()`, `preview()` |
| `monitoring/web/index.html`, `style.css`, `app.js` | Dashboard; polling `/api/dashboard` tiap 2 detik dengan Fetch |
| `tests/test_pipeline.py`, `tests/measure.py`, `tests/__init__.py` | 10 uji otomatis dan benchmark |
| `bukti/` | `uji_fungsional.txt`, `hasil_pengujian.json`, `uji_demo.json`, `screenshot/` |

## Yang dikerjakan

- **API:**

  | Endpoint | Fungsi |
  |---|---|
  | `GET /` | Dashboard |
  | `GET /api/health` | Status layanan |
  | `GET /api/dashboard` | Snapshot metrik, ringkasan, workflow, audit |
  | `POST /api/readings` | Ingest stream, HTTP 201 |
  | `POST /api/batch/run` | Antrekan batch, HTTP 202 |

- **Keamanan:**
  - Bearer token dibandingkan dengan `compare_digest`; tanpa token yang benar → 401.
  - Hanya `application/json` (selain itu 415), wajib ada isi (400), maksimal 16 KiB (413), UTF-8 lengkap (400).
  - Dashboard membaca lewat koneksi read-only.
- **Dashboard:**
  - Suhu terkini (stream valid terbaru) dan grafik jendela 1 menit.
  - Riwayat harian.
  - Jumlah raw per outcome, status aktivitas stream (aktif hingga max(30 detik, 3× interval)), rata-rata latensi 60 pesan terakhir.
  - Riwayat workflow, notifikasi, dan tabel audit kualitas data.
- **Pengujian:** 10 uji lulus; benchmark 120 pesan; tampilan dicek di Chromium 1.160 px dan 390 px.

## Cara mencoba

```powershell
py -3 -m unittest discover -s tests -v
py -3 -m tests.measure
py -3 run.py quality      # saat demo berjalan, lihat tabel Kualitas data
```

## Hasil (dari `bukti/`)

| Aspek | Hasil |
|---|---|
| Fungsional | 9 input → 5 valid, 1 duplikat, 3 invalid; dashboard HTTP 200 |
| Kualitas data | 77,0 F → 25 °C; kosong dan 99 °C ditolak |
| Performa | 120/120 valid, median RTT 0,997 ms, p95 1,270 ms, 950,12 pesan/detik |
| Keamanan | Tanpa token → HTTP 401; tulis lewat koneksi baca ditolak |
| Dashboard | Suhu terkini 26,17 °C; 687 raw = 683 valid + 1 duplikat + 3 invalid |

Angka benchmark bergantung pada mesin. Jika `tests.measure` dijalankan di laptop lain, angkanya akan berbeda. Yang dilaporkan adalah hasil di `bukti/hasil_pengujian.json`.

## Bagian laporan

Subbab 3.6, 4.1–4.2, BAB V.

## Siap ditanya


- **Bagaimana memastikan dashboard berasal dari pipeline?** Dashboard hanya membaca `/api/dashboard`, yang query ke tabel olahan dan ringkasan; baris audit bisa ditelusuri ke `raw_id`.
- **Apa arti p95 1,270 ms?** 95% pengiriman selesai ≤ 1,270 ms pada uji itu (satu pengirim berurutan, loopback).
- **Kenapa angka di layar bisa tertinggal ±2 detik?** Polling setiap 2 detik; itu terpisah dari latensi pemrosesan.
- **Kenapa endpoint baca tidak pakai token?** Server hanya mendengar di 127.0.0.1 dan endpoint baca tidak mengubah data; endpoint tulis yang dilindungi.
