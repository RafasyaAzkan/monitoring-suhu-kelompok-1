# Kontribusi: Achmad Roychanul Arifin (245150300111045)

**Peran:** Akuisisi data dan streaming
**Ketentuan tugas:** A. Data Acquisition and Ingestion, sebagian D (stream processing)

## Berkas

| Berkas | Isi |
|---|---|
| `monitoring/simulator.py` | `generate_history()`, `new_reading()`, `send_reading()`, `request_json()`, `stream()` |
| `data/contoh.csv` | 9 baris uji: `hist-a` … `hist-time` |

## Yang dikerjakan

- **`generate_history()`**: membuat `runtime/histori.csv` untuk 7 hari penuh sebelum hari ini, satu pembacaan per 15 menit (96/hari, 672 valid) + 4 baris uji (1 duplikat, suhu kosong, 99 °C, waktu `kemarin`), total 676 baris. Suhu = 26,1 + 2·cos((jam − 14)·2π/24) + pergeseran 0,38 per hari (siklus 5 hari) + acak ±0,45 dengan seed 2026, jadi puncaknya sekitar pukul 14.00. Satu nilai ditulis dengan koma desimal dan satu dalam Fahrenheit untuk menguji normalisasi. Jika file sudah ada, generator tidak menimpanya.
- **`stream()`**: mengirim satu JSON per `POST /api/readings` setiap 10 detik (±8.640 pesan/hari). Suhu dibuat dengan `26,3 + 1,5·sin(i/9)` ± 0,2 (seed 21). Jika server mengembalikan 5xx atau koneksi gagal, pesan yang **sama** (event_id sama) dicoba ulang hingga 3 kali dengan jeda 1 detik, lalu dicatat `simulator.dropped`.
- **`new_reading()`**: membuat event_id baru (UUID), `room_id` R01, waktu sekarang ber-offset WIB.
- **`data/contoh.csv`**: kasus yang hasilnya bisa dihitung manual:

  | event_id | Kasus | Hasil |
  |---|---|---|
  | `hist-a` | 24 C | valid |
  | `hist-b` (2×) | `r01`, `"26,0"`, `c` | 1 valid + 1 duplikat |
  | `hist-c` | 82.4 F | valid → 28 °C |
  | `hist-d`, `hist-e` | 25 C, 29 C | valid |
  | `hist-missing` | suhu kosong | `missing_temperature` |
  | `hist-range` | 99 C | `out_of_range` |
  | `hist-time` | waktu `kemarin` | `invalid_time` |

  Hasilnya 5 valid, 1 duplikat, 3 invalid; rata-rata 1 Des = (24+26+28)/3 = 26 °C, 2 Des = (25+29)/2 = 27 °C.

## Cara mencoba

```powershell
py -3 run.py generate    # hanya membuat CSV histori
py -3 run.py serve       # terminal 1
py -3 run.py simulate    # terminal 2, mengirim stream
```

## Uji yang membuktikan bagian ini

- `test_stream_window_including_late_event`: 26 °C dan 28 °C di menit yang sama → rata-rata 27 °C; pesan terlambat masuk menit observasinya.
- `test_parallel_replays_only_commit_one_measurement`: 4 kiriman ID sama → 1 valid, 3 duplikat.
- Benchmark `tests.measure`: 120/120 pesan valid.

## Bagian laporan

Subbab 2.1, 3.1, 3.4.

## Siap ditanya

- **Kenapa HTTP POST, bukan Kafka/MQTT?** Satu sensor, satu pesan per 10 detik; broker belum dibutuhkan. Kafka/MQTT jadi pengembangan saat sensor bertambah.
- **Kenapa retry memakai event_id yang sama?** Supaya kalau pesan sebenarnya sudah tersimpan tapi responsnya hilang, kiriman ulang tercatat duplikat, bukan data ganda.
- **Kenapa data sintetis?** Diizinkan ketentuan tugas; seed tetap membuat uji bisa diulang dan dihitung manual.
