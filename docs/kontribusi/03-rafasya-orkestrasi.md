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
- **Urutan `_load()`:**
  1. Baca file dan hitung SHA-256. Jika sudah ada di `batch_files`, lewati.
  2. Cek header lima kolom.
  3. `store_event()` setiap baris.
  4. `refresh_day()` untuk tanggal yang terdampak.
  5. Catat `batch_files` dan status success.

  Semuanya dalam **satu transaksi**.
- **Retry:** gagal → status `retrying`, jeda 2 detik, maksimal 3 percobaan → `failed` + baris `notifications`. Run sukses berikutnya mengisi `resolved_at`.
- **`run.py`:**
  - Validasi konfigurasi (port 1–65535, interval > 0).
  - Token dibuat otomatis ke `runtime/api.token` (izin 0600) atau dibaca dari `PID_API_TOKEN`, harus 24–128 karakter.
  - Log `runtime/pipeline.log` berotasi 1 MB, 2 arsip.
- **Integrasi:** mode `demo` menjalankan generator, server, workflow, dan simulator (thread `sensor-simulator`) sekaligus di 127.0.0.1:8000.

## Cara mencoba (demo kegagalan)

```powershell
py -3 run.py demo
# terminal kedua:
Rename-Item .\runtime\histori.csv histori.simpan.csv
py -3 run.py batch            # tunggu status Gagal + notifikasi
Rename-Item .\runtime\histori.simpan.csv histori.csv
py -3 run.py batch            # status Berhasil, notifikasi pulih
```

## Uji yang membuktikan bagian ini

- `test_retry_exhausted_notifies_then_recovers`: 3 percobaan → notifikasi → pulih.
- `test_interval_scheduler_and_idempotence`: jadwal berjalan, file sama tidak dimuat ulang.
- `test_incomplete_csv_rolls_back_all_rows`: rollback saat CSV rusak.

## Bagian laporan

Subbab 2.2, 3.5, 3.7, 4.3–4.4, 5.6.

## Siap ditanya

- **Kenapa tidak pakai Airflow?** Hanya ada satu alur batch. Jadwal, urutan, retry, status, dan notifikasi sudah ditangani `BatchWorkflow` tanpa layanan tambahan.
- **Kenapa run #2 gagal sekitar 4 detik?** Dua jeda retry × 2 detik + waktu proses.
- **Kalau pindah ke cloud?** Satu VM + volume persisten untuk SQLite dan CSV, reverse proxy HTTPS. Beban naik → PostgreSQL, broker pesan, scheduler terpisah.
- **Kenapa interval dihitung sejak run selesai?** Agar run tidak bertumpuk jika satu batch berjalan lama.
