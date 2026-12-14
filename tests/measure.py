from math import ceil
from statistics import median
from time import perf_counter
import json
import platform
import sqlite3

from monitoring.simulator import new_reading, send_reading
from tests.test_pipeline import read_dashboard, running_pipeline


def main() -> None:
    events = 120
    roundtrips = []
    with running_pipeline(generated=True) as (server, _, token, startup):
        start = perf_counter()
        for index in range(events):
            reading = new_reading(25 + index % 4)
            sent = perf_counter()
            status, result = send_reading(server.url, token, reading)
            roundtrips.append((perf_counter() - sent) * 1000)
            if status != 201 or result['outcome'] != 'accepted':
                raise RuntimeError(f'Gagal memproses event {index}.')
        duration = perf_counter() - start
        final = read_dashboard(server)
        accepted = final['counts']['accepted'] - startup['counts']['accepted']
        if accepted != events:
            raise RuntimeError(f'Pembacaan valid {accepted}, diharapkan {events}.')
        print(json.dumps({
            'environment': {'os': platform.system(), 'arch': platform.machine(),
                            'python': platform.python_version(), 'sqlite': sqlite3.sqlite_version},
            'batch': startup['runs'][0],
            'stream': {'submitted': events, 'accepted': accepted,
                       'roundtrip_median_ms': round(median(roundtrips), 3),
                       'roundtrip_p95_ms': round(sorted(roundtrips)[ceil(0.95 * events) - 1], 3),
                       'wall_seconds': round(duration, 3),
                       'throughput_per_second': round(events / duration, 2),
                       'recent_processing_avg_ms': final['metrics']['avg_ms'],
                       'window_samples': sum(row['samples'] for row in final['minutes'])},
        }, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
