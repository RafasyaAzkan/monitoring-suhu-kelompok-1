# Kontribusi: Rafasya Azka Nurfadhilah (245150307111031)

**Peran:** Orkestrasi dan integrasi
**Ketentuan tugas:** E. Workflow Orchestration, G. Infrastructure and Deployment, sebagian H (logging dan error handling)

## Berkas

| Berkas | Isi |
|---|---|
| `monitoring/workflow.py` | `BatchWorkflow`: `start()`, `request_run()`, `_schedule()`, `_run()`, `_load()`, `_fail()`, `close()` |
| `run.py` | CLI: `demo`, `serve`, `generate`, `simulate`, `batch`, `quality`; token API; logging berotasi |
| `config.toml`, `requirements.txt`, `.gitignore`, `monitoring/__init__.py` | Konfigurasi, dependensi (hanya pustaka standar), pengecualian runtime |
| `README.md`, `CONTRIBUTING.md`, `.github/` | Panduan instalasi dan alur kerja kelompok |

## Yang dikerjakan

- **Pemicu:** `startup` (run awal), `scheduled` (60 detik setelah run sebelumnya selesai), `manual` (`POST /api/batch/run` atau `py -3 run.py batch`). Antrean manual berukuran 1, satu worker.
- **Urutan pekerjaan** dalam satu transaksi SQLite
  1. Jika belum ada impor yang berhasil di `batch_files`, baca dan validasi CSV. Catat SHA-256 sekali untuk audit.
  2. Periksa baris dengan `raw_id` lebih besar dari penanda terakhir. Periksa konsistensi status dengan pengukuran valid.
  3. Pilih tanggal WIB yang menerima sampel valid baru dan hitung ulang pengukuran CSV serta sensor untuk tanggal itu.
  4. Simpan ringkasan, posisi terakhir, status dan waktu pulih secara atomik.
- **Retry:** gagal → status `retrying`, jeda 2 detik, maksimal 3 percobaan → `failed` + baris `notifications`. Run sukses berikutnya mengisi `resolved_at`.
- **`run.py`:**
  - Validasi konfigurasi (port 1–65535, interval > 0).
  - Token dibuat otomatis ke `runtime/api.token` (izin 0600) atau dibaca dari `PID_API_TOKEN`, harus 24–128 karakter.
  - Log `runtime/pipeline.log` berotasi 1 MB, 2 arsip.
- **Integrasi:** mode `demo` menjalankan generator, server, workflow, dan simulator (thread `sensor-simulator`) sekaligus di 127.0.0.1:8000.

## Cara mencoba

```powershell
py -3 -m tests.demo_revisi
```

Buka URL di terminal dan ikuti enam tahap dalam [panduan revisi](../REVISI.md). Untuk membuktikan penjadwalan otomatis, jalankan juga `py -3 run.py demo` dan amati satu siklus 60 detik.

## Uji yang membuktikan bagian ini

- `test_retry_exhausted_notifies_then_recovers`: 3 percobaan → notifikasi → pulih.
- `test_interval_scheduler_and_idempotence`: jadwal berjalan, tanpa data baru rekap tidak berubah.
- `test_scheduled_batch_without_csv` memeriksa penjadwalan setelah file dipindahkan.
- `test_upgrade_and_restart_without_source` membuktikan migrasi data stream lama dan restart.
- `test_incomplete_csv_rolls_back_all_rows`: rollback saat CSV rusak.

## Bagian laporan

Bagian 8.D–8.H, 9 dan 10.

## Siap ditanya

- **Kenapa tidak pakai Airflow?** Hanya ada satu alur batch. Jadwal, urutan, retry, status, dan notifikasi sudah ditangani `BatchWorkflow` tanpa layanan tambahan.
- **Kenapa run #3 pada demo terpandu gagal sekitar 4 detik?** Dua jeda retry × 2 detik + waktu proses.
- **Kalau pindah ke cloud?** Satu VM + volume persisten untuk SQLite dan CSV, reverse proxy HTTPS. Beban naik → PostgreSQL, broker pesan, scheduler terpisah.
- **Kenapa interval dihitung sejak run selesai?** Agar run tidak bertumpuk jika satu batch berjalan lama.
