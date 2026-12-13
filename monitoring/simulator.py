from datetime import datetime, time, timedelta
from pathlib import Path
from random import Random
from threading import Event
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener
from uuid import uuid4
import csv
import json
import logging
import math

from .pipeline import CSV_FIELDS
from .storage import WIB, timestamp


LOG = logging.getLogger('simulator')
HTTP = build_opener(ProxyHandler({}))


def generate_history(path: Path, days: int = 7) -> bool:
    """Buat riwayat sebelum hari ini di WIB. File yang sudah ada dipertahankan."""
    rng = Random(2026)
    start_date = datetime.now(WIB).date() - timedelta(days=days)
    first = datetime.combine(start_date, time.min, WIB)
    try:
        handle = path.open('x', encoding='utf-8', newline='')
    except FileExistsError:
        return False
    with handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for index in range(days * 96):
            observed = first + timedelta(minutes=index * 15)
            hour = observed.hour + observed.minute / 60
            day_offset = (index // 96) % 5
            value = 26.1 + 2.0 * math.cos((hour - 14) * math.tau / 24)
            value += 0.38 * day_offset + rng.uniform(-0.45, 0.45)
            record = {
                'event_id': observed.strftime('hist-%Y%m%d-%H%M'),
                'room_id': 'R01', 'observed_at': observed.isoformat(),
                'temperature': f'{value:.2f}', 'unit': 'C',
            }
            if index == 2:
                record['temperature'] = record['temperature'].replace('.', ',')
            if index == 3:
                record['temperature'] = f'{value * 9 / 5 + 32:.2f}'
                record['unit'] = 'F'
            writer.writerow(record)
            if index == 0:
                writer.writerow(record)
                writer.writerow({**record, 'event_id': 'hist-missing-value', 'temperature': ''})
                writer.writerow({**record, 'event_id': 'hist-out-of-range', 'temperature': '99'})
                writer.writerow({**record, 'event_id': 'hist-invalid-time', 'observed_at': 'kemarin'})
    return True


def request_json(base: str, route: str, *, token: str | None = None, payload: dict | None = None):
    headers = {'Accept': 'application/json'}
    if token is not None:
        headers['Authorization'] = f'Bearer {token}'
    body = None
    if payload is not None:
        body = json.dumps(payload, ensure_ascii=True).encode('utf-8')
        headers['Content-Type'] = 'application/json'
    request = Request(base + route, data=body, headers=headers)
    try:
        with HTTP.open(request, timeout=8) as response:
            return response.status, json.load(response)
    except HTTPError as error:
        with error:
            return error.code, json.load(error)


def new_reading(value: float = 26.0) -> dict:
    return {'event_id': f'live-{uuid4().hex}', 'room_id': 'R01',
            'observed_at': timestamp(), 'temperature': value, 'unit': 'C'}


def send_reading(base: str, token: str, record: dict) -> tuple[int, dict]:
    return request_json(base, '/api/readings', token=token, payload=record)


def stream(base: str, token: str, interval: float, stop: Event) -> None:
    rng = Random(21)
    index = 0
    while not stop.is_set():
        temperature = 26.3 + 1.5 * math.sin(index / 9) + rng.uniform(-0.2, 0.2)
        record = new_reading(round(temperature, 2))
        for attempt in range(1, 4):
            try:
                status, result = send_reading(base, token, record)
                if status < 500:
                    if status != 201:
                        LOG.error('simulator.rejected http=%d', status)
                    else:
                        LOG.info('simulator.sent raw=%s outcome=%s', result['raw_id'], result['outcome'])
                    break
                LOG.warning('simulator.retry attempt=%d http=%d', attempt, status)
            except (OSError, URLError, ValueError) as error:
                LOG.warning('simulator.retry attempt=%d error=%s', attempt, type(error).__name__)
            if attempt < 3 and stop.wait(1):
                return
        else:
            LOG.error('simulator.dropped event=%s attempts=3', record['event_id'])
        index += 1
        stop.wait(interval)

