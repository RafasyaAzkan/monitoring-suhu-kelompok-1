# Kontribusi: Alviano Keenan Putra Renardi (245150307111024)

**Peran:** Penyimpanan dan kualitas data
**Ketentuan tugas:** B. Data Modeling and Storage, C. ETL/ELT and Data Quality, sebagian D (batch aggregation)

## Berkas

| Berkas | Isi |
|---|---|
| `monitoring/schema.sql` | 8 tabel dan 4 indeks eksplisit |
| `monitoring/storage.py` | `WIB`, `timestamp()`, `connect()` (termasuk mode read-only), `initialize()`, `transaction()` |
| `monitoring/pipeline.py` | `CSV_FIELDS`, `normalize()`, `store_event()`, `update_minute()`, `refresh_day()` |

## Yang dikerjakan

- **Skema:** `raw_events` (semua input + outcome/reason), `measurements` (valid, `event_id` unik), `daily_summary`, `minute_summary`, `workflow_runs`, `batch_files` (hash SHA-256), `notifications`, dan penanda rekap `batch_progress`. Indeks untuk pembacaan terbaru per source/waktu, ringkasan per tanggal, dan audit raw per source.
- **Penyimpanan:** SQLite mode WAL agar dashboard bisa membaca saat ada penulisan; koneksi read-only untuk dashboard; semua penulisan dalam transaksi dan memakai parameter SQL.
- **`normalize()`**, aturan kualitas dan kode alasannya:

  | Pemeriksaan | Kode alasan |
  |---|---|
  | JSON rusak / bukan objek / kolom berlebih | `malformed_json`, `invalid_shape` |
  | `event_id` 1–80 karakter `[A-Za-z0-9_-]` | `invalid_id` |
  | `room_id` (trim, kapital) harus R01 | `invalid_room` |
  | Waktu ISO 8601 wajib ber-offset → WIB | `invalid_time` |
  | Suhu kosong | `missing_temperature` |
  | Suhu bukan angka / tak terhingga (koma → titik) | `invalid_temperature` |
  | Satuan C atau F (F → (°F − 32) × 5/9) | `invalid_unit` |
  | Rentang 0–60 °C | `out_of_range` |

- **`store_event()`**: simpan raw dulu (`pending`), validasi, `INSERT … ON CONFLICT(event_id) DO NOTHING` ke `measurements`; jika tidak ada baris baru → `duplicate` (`duplicate_id`). Waktu proses dicatat di `processing_ms`.
- **`update_minute()`**: jendela stream per menit WIB, inkremental (count, total, min, max).
- **`refresh_day()`**: ringkasan harian batch dihitung ulang dengan COUNT/AVG/MIN/MAX.

## Uji yang membuktikan bagian ini

- `test_normalization_and_timezone`, `test_quality_reasons`: konversi dan kode alasan.
- `test_batch_dataset_and_dashboard_assets`: `data/contoh.csv` → 5 valid, 1 duplikat, 3 invalid; 26 °C dan 27 °C.
- `test_malformed_json_is_audited`: JSON rusak tetap tercatat di raw.
- `test_incomplete_csv_rolls_back_all_rows`: CSV rusak → rollback.

## Bagian laporan

Subbab 2.3, 3.2, 3.3, 5.4.

## Siap ditanya

- **Kenapa SQLite, bukan PostgreSQL/MongoDB/data lake?** Satu host, satu ruang, beban tulis rendah; transaksi dan WAL sudah cukup. Banyak penulis → PostgreSQL.
- **Bedanya hash file dan event_id?** Hash mencatat isi CSV yang diimpor. Adanya catatan impor mencegah pembacaan ulang. Dengan event_id unik, satu pembacaan tidak dihitung dua kali.
- **Kenapa data yang ditolak tetap disimpan?** Jejak audit: setiap angka di dashboard bisa ditelusuri ke input asli dan alasan penolakannya.
- **Kenapa stream inkremental tapi batch dihitung ulang?** Stream datang satu per satu sehingga cukup menambah jumlah/total; batch mengolah sekumpulan baris baru dari SQLite dan menghitung ulang tanggal yang terdampak agar pesan terlambat ikut terhitung.
