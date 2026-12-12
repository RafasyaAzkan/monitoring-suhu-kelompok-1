# Kontribusi Anggota Kelompok 1

Final Project Pemrosesan dan Infrastruktur Data – Kelas A
**Pipeline Data End-to-End untuk Monitoring Suhu Ruangan (R01)**

| Anggota | NIM | Komponen | Catatan |
|---|---|---|---|
| Achmad Roychanul Arifin | 245150300111045 | Akuisisi data dan streaming | [01-achmad-akuisisi-streaming.md](01-achmad-akuisisi-streaming.md) |
| Alviano Keenan Putra Renardi | 245150307111024 | Penyimpanan dan kualitas data | [02-alviano-storage-kualitas.md](02-alviano-storage-kualitas.md) |
| Rafasya Azka Nurfadhilah | 245150307111031 | Orkestrasi dan integrasi | [03-rafasya-orkestrasi.md](03-rafasya-orkestrasi.md) |
| Alexa Alfito Dealova | 245150307111033 | Dashboard, serving, dan evaluasi | [04-alexa-dashboard-evaluasi.md](04-alexa-dashboard-evaluasi.md) |

Pekerjaan bersama: uji integrasi ujung ke ujung, latihan demo, dan penyusunan laporan.

```
Sumber (CSV, simulator) ──► Ingestion ──► raw_events ──► Validasi ──► measurements ──► Ringkasan ──► API & Dashboard
   [Achmad]                 [Achmad]      [Alviano]      [Alviano]     [Alviano]       [Alviano]     [Alexa]
                     Orkestrasi batch, retry, notifikasi, integrasi: [Rafasya]   Pengujian & bukti: [Alexa]
```
