# Alur Kerja Kelompok 1

Repository ini dikerjakan oleh empat anggota. Setiap komponen punya pemilik (lihat `.github/CODEOWNERS`), dan setiap perubahan masuk ke `main` lewat Pull Request yang direview anggota lain.

| Anggota | NIM | Komponen | Berkas utama |
|---|---|---|---|
| Achmad Roychanul Arifin | 245150300111045 | Akuisisi data dan streaming | `monitoring/simulator.py`, `data/contoh.csv` |
| Alviano Keenan Putra Renardi | 245150307111024 | Penyimpanan dan kualitas data | `monitoring/schema.sql`, `storage.py`, `pipeline.py` |
| Rafasya Azka Nurfadhilah | 245150307111031 | Orkestrasi dan integrasi | `monitoring/workflow.py`, `run.py`, `config.toml`, `README.md` |
| Alexa Alfito Dealova | 245150307111033 | Serving, dashboard, dan evaluasi | `monitoring/service.py`, `monitoring/web/`, `tests/`, `bukti/` |

## Aturan singkat

1. Jangan commit langsung ke `main`. Buat branch dari `main` yang terbaru.
2. Commit dari akun GitHub sendiri, dengan `user.email` yang sama dengan email akun tersebut.
3. Satu commit untuk satu perubahan yang jelas. Format pesan:
   - `feat(storage): skema raw_events dan measurements`
   - `fix(stream): pertahankan event_id saat kirim ulang`
   - `test: uji kualitas data`
   - `docs(kontribusi): catatan kontribusi Alviano`
4. Buka Pull Request, isi template, lalu minta review dari minimal satu anggota lain.
5. Setelah `run.py` masuk, reviewer menjalankan `py -3 run.py demo` dan uji otomatis sebelum menyetujui.
6. Berkas runtime (`runtime/`, `api.token`, `*.sqlite3`, log) tidak boleh di-commit.

## Urutan merge

Urutan ini mengikuti dependensi impor antarmodul:

| Langkah | Anggota | Berkas | Bergantung pada |
|---|---|---|---|
| 1 | Rafasya | Kerangka: `README.md`, `.gitignore`, `requirements.txt`, `config.toml`, `monitoring/__init__.py`, `.github/`, `CONTRIBUTING.md`, `docs/` | – |
| 2 | Alviano | `monitoring/schema.sql`, `storage.py`, `pipeline.py` | – |
| 3 | Achmad | `monitoring/simulator.py`, `data/contoh.csv` | pipeline, storage |
| 4 | Rafasya | `monitoring/workflow.py` | pipeline, storage |
| 5 | Alexa | `monitoring/service.py`, `monitoring/web/` | pipeline, storage, workflow |
| 6 | Rafasya | `run.py` | semua modul (demo bisa dijalankan) |
| 7 | Alexa | `tests/`, `bukti/` | semua modul |

Perintah lengkap ada di `docs/PANDUAN_COMMIT.md`.
