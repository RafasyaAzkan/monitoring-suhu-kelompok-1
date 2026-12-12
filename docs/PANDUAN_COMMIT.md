# Panduan Commit per Anggota

Setiap anggota meng-commit komponennya sendiri dari akun GitHub-nya, lalu digabung lewat Pull Request yang direview anggota lain. Riwayatnya terlihat di **Insights → Contributors**, **Commits**, dan **Pull requests**.

> Sebelum commit, pelajari dan coba dulu berkas yang akan kamu commit. Saat demo, dosen bisa bertanya ke siapa saja tentang bagian yang tercatat atas namanya.

## 0. Persiapan (semua anggota, sekali saja)

```bash
git config --global user.name  "Nama Lengkap"
git config --global user.email "email-yang-terdaftar-di-github@contoh.com"
```

Email harus sama dengan email akun GitHub, kalau tidak commit tidak terhitung sebagai kontribusi.

Kerjakan langkah **berurutan**. Langkah berikutnya baru dimulai setelah Pull Request sebelumnya di-merge, karena modul saling mengimpor.

## 1. Rafasya — kerangka

Branch `chore/kerangka`, reviewer **Alviano**. Berkas: `README.md`, `.gitignore`, `requirements.txt`, `config.toml`, `monitoring/__init__.py`, `CONTRIBUTING.md`, `.github/CODEOWNERS`, `.github/pull_request_template.md`, `docs/PANDUAN_COMMIT.md`, `docs/kontribusi/README.md`, `docs/arsitektur.png`.

```bash
# Sekali di awal: buat repo kosong di GitHub (tanpa README), undang anggota lain di Settings > Collaborators,
# lalu di Settings > Branches tambahkan aturan untuk main: "Require a pull request before merging" (1 approval).
git clone https://github.com/<akun>/<nama-repo>.git
cd <nama-repo>
git checkout -b chore/kerangka

# Salin SELURUH isi folder "berkas" di langkah ini ke folder repo (biarkan struktur foldernya).

git add "README.md" ".gitignore" "requirements.txt" "config.toml"
git commit -m "chore: kerangka proyek, konfigurasi, dan README"
git add "monitoring/__init__.py"
git commit -m "chore: paket monitoring"
git add "CONTRIBUTING.md" ".github/CODEOWNERS" ".github/pull_request_template.md" "docs/PANDUAN_COMMIT.md" "docs/kontribusi/README.md" "docs/arsitektur.png"
git commit -m "docs: aturan kontribusi, CODEOWNERS, dan diagram arsitektur"
git push -u origin chore/kerangka

# Buka GitHub > Pull requests > New pull request (chore/kerangka -> main), isi template,
# minta review ke Alviano. Setelah Alviano approve, klik Merge.
```

## 2. Alviano — storage kualitas

Branch `feat/storage-quality`, reviewer **Rafasya**. Berkas: `monitoring/schema.sql`, `monitoring/storage.py`, `monitoring/pipeline.py`, `docs/kontribusi/02-alviano-storage-kualitas.md`.

```bash
git checkout main
git pull
git checkout -b feat/storage-quality

# Salin SELURUH isi folder "berkas" di langkah ini ke folder repo (biarkan struktur foldernya).

git add "monitoring/schema.sql"
git commit -m "feat(storage): skema raw, data valid, ringkasan, dan audit workflow"
git add "monitoring/storage.py"
git commit -m "feat(storage): koneksi SQLite WAL, mode read-only, dan transaksi"
git add "monitoring/pipeline.py"
git commit -m "feat(quality): validasi, normalisasi Celsius dan WIB, deduplikasi, dan agregasi"
git add "docs/kontribusi/02-alviano-storage-kualitas.md"
git commit -m "docs(kontribusi): catatan kontribusi Alviano"
git push -u origin feat/storage-quality

# Buka GitHub > Pull requests > New pull request (feat/storage-quality -> main), isi template,
# minta review ke Rafasya. Setelah Rafasya approve, klik Merge.
```

## 3. Achmad — ingestion stream

Branch `feat/ingestion-stream`, reviewer **Alviano**. Berkas: `monitoring/simulator.py`, `data/contoh.csv`, `docs/kontribusi/01-achmad-akuisisi-streaming.md`.

```bash
git checkout main
git pull
git checkout -b feat/ingestion-stream

# Salin SELURUH isi folder "berkas" di langkah ini ke folder repo (biarkan struktur foldernya).

git add "monitoring/simulator.py"
git commit -m "feat(ingestion): generator CSV historis dan simulator stream"
git add "data/contoh.csv"
git commit -m "feat(data): dataset contoh untuk uji kualitas data"
git add "docs/kontribusi/01-achmad-akuisisi-streaming.md"
git commit -m "docs(kontribusi): catatan kontribusi Achmad"
git push -u origin feat/ingestion-stream

# Buka GitHub > Pull requests > New pull request (feat/ingestion-stream -> main), isi template,
# minta review ke Alviano. Setelah Alviano approve, klik Merge.
```

## 4. Rafasya — workflow

Branch `feat/workflow`, reviewer **Achmad**. Berkas: `monitoring/workflow.py`.

```bash
git checkout main
git pull
git checkout -b feat/workflow

# Salin SELURUH isi folder "berkas" di langkah ini ke folder repo (biarkan struktur foldernya).

git add "monitoring/workflow.py"
git commit -m "feat(workflow): scheduler batch, antrean manual, retry, dan notifikasi"
git push -u origin feat/workflow

# Buka GitHub > Pull requests > New pull request (feat/workflow -> main), isi template,
# minta review ke Achmad. Setelah Achmad approve, klik Merge.
```

## 5. Alexa — api dashboard

Branch `feat/dashboard`, reviewer **Achmad**. Berkas: `monitoring/service.py`, `monitoring/web/index.html`, `monitoring/web/style.css`, `monitoring/web/app.js`.

```bash
git checkout main
git pull
git checkout -b feat/dashboard

# Salin SELURUH isi folder "berkas" di langkah ini ke folder repo (biarkan struktur foldernya).

git add "monitoring/service.py"
git commit -m "feat(api): endpoint baca, ingest, dan pemicu batch dengan Bearer token"
git add "monitoring/web/index.html" "monitoring/web/style.css" "monitoring/web/app.js"
git commit -m "feat(dashboard): suhu terkini, grafik per menit, riwayat harian, dan status workflow"
git push -u origin feat/dashboard

# Buka GitHub > Pull requests > New pull request (feat/dashboard -> main), isi template,
# minta review ke Achmad. Setelah Achmad approve, klik Merge.
```

## 6. Rafasya — cli integrasi

Branch `feat/cli`, reviewer **Alexa**. Berkas: `run.py`, `docs/kontribusi/03-rafasya-orkestrasi.md`.

```bash
git checkout main
git pull
git checkout -b feat/cli

# Salin SELURUH isi folder "berkas" di langkah ini ke folder repo (biarkan struktur foldernya).

git add "run.py"
git commit -m "feat: CLI demo, serve, generate, simulate, batch, dan quality"
git add "docs/kontribusi/03-rafasya-orkestrasi.md"
git commit -m "docs(kontribusi): catatan kontribusi Rafasya"
git push -u origin feat/cli

# Buka GitHub > Pull requests > New pull request (feat/cli -> main), isi template,
# minta review ke Alexa. Setelah Alexa approve, klik Merge.
```

## 7. Alexa — pengujian bukti

Branch `test/evaluasi`, reviewer **Rafasya**. Berkas: `tests/__init__.py`, `tests/test_pipeline.py`, `tests/measure.py`, `bukti/uji_fungsional.txt`, `bukti/hasil_pengujian.json`, `bukti/uji_demo.json`, `bukti/screenshot/dashboard.png`, `bukti/screenshot/audit-kualitas-data.png`, `bukti/screenshot/run2-gagal-notifikasi.png`, `bukti/screenshot/run3-pulih.png`, `docs/kontribusi/04-alexa-dashboard-evaluasi.md`.

```bash
git checkout main
git pull
git checkout -b test/evaluasi

# Salin SELURUH isi folder "berkas" di langkah ini ke folder repo (biarkan struktur foldernya).

git add "tests/__init__.py" "tests/test_pipeline.py"
git commit -m "test: uji kualitas data, integrasi, kegagalan, dan keamanan"
git add "tests/measure.py"
git commit -m "test: benchmark latensi dan throughput"
git add "bukti/uji_fungsional.txt" "bukti/hasil_pengujian.json" "bukti/uji_demo.json"
git commit -m "docs(bukti): hasil uji otomatis dan benchmark"
git add "bukti/screenshot/dashboard.png" "bukti/screenshot/audit-kualitas-data.png" "bukti/screenshot/run2-gagal-notifikasi.png" "bukti/screenshot/run3-pulih.png"
git commit -m "docs(bukti): tangkapan layar dashboard, audit, dan pemulihan"
git add "docs/kontribusi/04-alexa-dashboard-evaluasi.md"
git commit -m "docs(kontribusi): catatan kontribusi Alexa"
git push -u origin test/evaluasi

# Buka GitHub > Pull requests > New pull request (test/evaluasi -> main), isi template,
# minta review ke Rafasya. Setelah Rafasya approve, klik Merge.
```

## 8. Cek akhir (siapa saja)

- [ ] `git clone` ke folder baru, ikuti README, `py -3 run.py demo` berjalan
- [ ] `py -3 -m unittest discover -s tests -v` lulus dari hasil clone tersebut
- [ ] Tidak ada `runtime/`, `api.token`, `*.sqlite3`, atau `*.log` di repository
- [ ] Insights → Contributors menampilkan keempat anggota
- [ ] Username di `.github/CODEOWNERS` sudah diganti
- [ ] URL repository sudah ditulis di Lampiran A laporan
- [ ] Repository bisa dibuka dosen (publik, atau dosen sudah diundang)
