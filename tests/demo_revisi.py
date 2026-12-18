"""Demo langsung dari sumber hingga dashboard dengan database sementara."""

from argparse import ArgumentParser
from datetime import datetime, timedelta
import json
import logging

from monitoring.simulator import new_reading, request_json, send_reading
from monitoring.storage import WIB, transaction
from tests.test_pipeline import running_pipeline, read_dashboard, wait_for


def run_batch(server, token, expected='success'):
    previous = read_dashboard(server)['runs'][0]['run_id']
    status, _ = request_json(server.url, '/api/batch/run', token=token, payload={})
    if status != 202:
        raise RuntimeError(f'Pemicu batch ditolak dengan HTTP {status}.')
    return wait_for(server, lambda d: d['runs'][0]['run_id'] > previous
                    and d['runs'][0]['status'] == expected)


def demo(auto):
    results = {}

    def show(step, message, data, expected):
        batch = data['batch']
        actual = (batch['summarized'], batch['pending'])
        if expected != actual:
            raise AssertionError(f'{step}: {actual} berbeda dari target {expected}')
        results[step] = {'counts': data['counts'], 'batch': batch, 'run': data['runs'][0],
                         'latest_day': data['daily'][0], 'alerts': data['alerts']}
        if not auto:
            print(f'\n{message}\n{actual[0]} sampel direkap, {actual[1]} menunggu batch.')
            input('Periksa dashboard, lalu tekan Enter untuk melanjutkan. ')

    # Interval panjang memberi waktu presenter menjelaskan setiap tahap.
    # Semua pemicu selain startup menggunakan endpoint manual yang sama dengan CLI.
    with running_pipeline(batch_interval=3600, generated=True, retry_delay=2) as (server, history, token, first):
        if not auto:
            print(f'Buka {server.url}/ di browser. Folder uji sementara: {history.parent}')
            print('Contoh CSV:', *history.read_text(encoding='utf-8').splitlines()[:3], sep='\n')
            print('Database uji:', server.database)
        show('awal', '1. CSV awal berisi 676 baris, termasuk 4 baris yang disaring.', first, (672, 0))
        history.rename(history.with_suffix('.selesai'))
        now = datetime.now(WIB)
        # Pada lima menit pertama suatu hari, pertahankan semua contoh di hari yang sama.
        start = max(now.replace(hour=0, minute=0, second=0, microsecond=0), now - timedelta(minutes=5))
        values = [('77,0', 'F'), (26, 'C'), (27, 'C'), (28, 'C'), (29, 'C'), (30, 'C')]
        messages = [{**new_reading(), 'temperature': value, 'unit': unit,
                     'observed_at': (start + (now - start) * index / 5).isoformat()}
                    for index, (value, unit) in enumerate(values)]
        messages.extend([messages[0], new_reading(99)])
        for message in messages:
            code, reply = send_reading(server.url, token, message)
            if not auto:
                print(f"HTTP {code}   {message['temperature']} {message['unit']}   {reply['outcome']}")
        unauthorized, _ = request_json(server.url, '/api/batch/run', payload={})
        if unauthorized != 401:
            raise AssertionError('Permintaan tanpa token seharusnya ditolak.')
        results['tanpa_token'] = unauthorized
        show('masuk', '2. File awal sudah dipindah. Enam pembacaan lolos, satu duplikat dan satu ditolak.',
             read_dashboard(server), (672, 6))
        after = run_batch(server, token)
        if after['daily'][0]['avg_c'] != 27.5:
            raise AssertionError('Rata-rata enam pengukuran harus 27,5 derajat Celsius.')
        show('rekap', '3. SQLite menyediakan enam pengukuran baru. Rerata hari ini 27,5 derajat Celsius.',
             after, (678, 0))
        # Simulasi hanya pada database sementara, setelah penulisan rekap,
        # sebelum posisi batch disimpan. Tidak mengubah database pengguna.
        send_reading(server.url, token, new_reading(24))
        with transaction(server.database) as c:
            c.execute("""CREATE TRIGGER gangguan_uji BEFORE UPDATE ON batch_progress
                         BEGIN SELECT RAISE(ABORT, 'simulasi gagal menyimpan progres'); END""")
        if not auto:
            print('Perhatikan Retry dan Gagal di Workflow batch. Ada tiga percobaan.')
        failed = run_batch(server, token, 'failed')
        if failed['runs'][0]['attempts'] != 3 or failed['alerts'][0]['resolved_at']:
            raise AssertionError('Percobaan ulang atau notifikasi gagal tidak sesuai.')
        show('gagal', '4. Transaksi dibatalkan. Satu pengukuran tetap aman di measurements.',
             failed, (678, 1))
        with transaction(server.database) as c:
            c.execute('DROP TRIGGER gangguan_uji')
        recovered = run_batch(server, token)
        if not recovered['alerts'][0]['resolved_at']:
            raise AssertionError('Notifikasi belum pulih.')
        show('pulih', '5. Pemulihan berhasil. Pembacaan yang tertunda kini masuk satu kali.',
             recovered, (679, 0))
        replay = run_batch(server, token)
        if replay['runs'][0]['rows_read'] or replay['daily'] != recovered['daily']:
            raise AssertionError('Menjalankan ulang batch mengubah rekap tanpa input baru.')
        show('ulang', '6. Tanpa input baru, jumlah sampel tetap sama. Enter menutup demo sementara.',
             replay, (679, 0))
    if auto:
        print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--auto', action='store_true', help='Jalankan semua tahap dan cetak JSON.')
    logging.basicConfig(level=logging.INFO, format='%(levelname)s %(message)s')
    demo(parser.parse_args().auto)
