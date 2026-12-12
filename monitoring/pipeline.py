from dataclasses import dataclass
from datetime import datetime
from math import isfinite
from time import perf_counter
import json
import re
import sqlite3

from .storage import WIB, timestamp


CSV_FIELDS = ('event_id', 'room_id', 'observed_at', 'temperature', 'unit')
EVENT_ID = re.compile(r'[A-Za-z0-9_\-]{1,80}')


class QualityError(ValueError):
    """Satu pembacaan tidak memenuhi kontrak data."""


@dataclass(frozen=True)
class Reading:
    event_id: str
    observed_at: datetime
    temperature_c: float


def normalize(payload: str) -> Reading:
    try:
        data = json.loads(payload)
    except (ValueError, RecursionError) as error:
        raise QualityError('malformed_json') from error
    if not isinstance(data, dict) or '__extra__' in data:
        raise QualityError('invalid_shape')

    event_id = data.get('event_id')
    if not isinstance(event_id, str) or EVENT_ID.fullmatch(event_id.strip()) is None:
        raise QualityError('invalid_id')
    room = data.get('room_id')
    if not isinstance(room, str) or room.strip().upper() != 'R01':
        raise QualityError('invalid_room')

    observed_at = data.get('observed_at')
    if not isinstance(observed_at, str):
        raise QualityError('invalid_time')
    try:
        observed = datetime.fromisoformat(observed_at.strip())
        if observed.tzinfo is None:
            raise ValueError('Offset waktu wajib diisi.')
        observed = observed.astimezone(WIB)
    except (ValueError, OverflowError) as error:
        raise QualityError('invalid_time') from error

    value = data.get('temperature')
    if value is None or (isinstance(value, str) and not value.strip()):
        raise QualityError('missing_temperature')
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise QualityError('invalid_temperature')
    try:
        temperature = float(value.strip().replace(',', '.') if isinstance(value, str) else value)
    except (ValueError, OverflowError) as error:
        raise QualityError('invalid_temperature') from error
    if not isfinite(temperature):
        raise QualityError('invalid_temperature')

    unit = data.get('unit')
    unit = unit.strip().upper().removeprefix('°') if isinstance(unit, str) else ''
    if unit == 'F':
        temperature = (temperature - 32) * 5 / 9
    elif unit != 'C':
        raise QualityError('invalid_unit')
    if not 0 <= temperature <= 60:
        raise QualityError('out_of_range')
    return Reading(event_id.strip(), observed, round(temperature, 3))


def store_event(
    connection: sqlite3.Connection,
    source: str,
    payload: str,
    *,
    run_id: int | None = None,
    csv_line: int | None = None,
) -> dict:
    """Simpan payload, validasi, dan perbarui hasil dalam satu transaksi pemanggil."""
    started = perf_counter()
    raw_id = connection.execute(
        '''INSERT INTO raw_events
           (source, received_at, payload, outcome, run_id, csv_line)
           VALUES (?, ?, ?, 'pending', ?, ?)''',
        (source, timestamp(), payload, run_id, csv_line),
    ).lastrowid

    date_wib = None
    try:
        reading = normalize(payload)
    except QualityError as error:
        outcome, reason = 'invalid', str(error)
    else:
        inserted = connection.execute(
            '''INSERT INTO measurements VALUES (?, ?, ?, 'R01', ?, ?, ?)
               ON CONFLICT(event_id) DO NOTHING''',
            (reading.event_id, raw_id, source, reading.observed_at.isoformat(timespec='milliseconds'),
             reading.observed_at.date().isoformat(), reading.temperature_c),
        )
        if inserted.rowcount == 0:
            outcome, reason = 'duplicate', 'duplicate_id'
        else:
            outcome, reason = 'accepted', None
            date_wib = reading.observed_at.date().isoformat()
            if source == 'stream':
                update_minute(connection, reading)

    elapsed = round((perf_counter() - started) * 1000, 3)
    connection.execute(
        'UPDATE raw_events SET outcome = ?, reason = ?, processing_ms = ? WHERE raw_id = ?',
        (outcome, reason, elapsed, raw_id),
    )
    return {'raw_id': raw_id, 'outcome': outcome, 'reason': reason,
            'date_wib': date_wib, 'processing_ms': elapsed}


def update_minute(connection: sqlite3.Connection, reading: Reading) -> None:
    minute = reading.observed_at.replace(second=0, microsecond=0).isoformat(timespec='seconds')
    value = reading.temperature_c
    connection.execute(
        '''INSERT INTO minute_summary VALUES (?, 1, ?, ?, ?)
           ON CONFLICT(minute_wib) DO UPDATE SET
             samples = samples + 1,
             sum_c = sum_c + excluded.sum_c,
             min_c = min(min_c, excluded.min_c),
             max_c = max(max_c, excluded.max_c)''',
        (minute, value, value, value),
    )


def refresh_day(connection: sqlite3.Connection, date_wib: str) -> None:
    connection.execute(
        '''INSERT INTO daily_summary
           SELECT date_wib, count(*), avg(temperature_c), min(temperature_c), max(temperature_c)
           FROM measurements WHERE source = 'batch' AND date_wib = ? GROUP BY date_wib
           ON CONFLICT(date_wib) DO UPDATE SET
             samples = excluded.samples, avg_c = excluded.avg_c,
             min_c = excluded.min_c, max_c = excluded.max_c''',
        (date_wib,),
    )
