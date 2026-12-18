from contextlib import closing
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from secrets import compare_digest
from urllib.parse import urlsplit
import json
import logging
import sqlite3

from .pipeline import store_event
from .storage import WIB, connect, timestamp, transaction
from .workflow import BatchWorkflow


LOG = logging.getLogger('service')
WEB = Path(__file__).with_name('web')
ASSETS = {'/': ('index.html', 'text/html'), '/style.css': ('style.css', 'text/css'),
          '/app.js': ('app.js', 'text/javascript')}
MAX_MESSAGE = 16_384


class PipelineServer(ThreadingHTTPServer):
    def __init__(self, port: int, database: Path, token: str, workflow: BatchWorkflow,
                 stream_interval: float):
        self.database = database
        self.token = token.encode('ascii')
        self.workflow = workflow
        self.stream_interval = stream_interval
        super().__init__(('127.0.0.1', port), Handler)

    @property
    def url(self) -> str:
        return f'http://127.0.0.1:{self.server_port}'


class Handler(BaseHTTPRequestHandler):
    server: PipelineServer

    def setup(self) -> None:
        self.request.settimeout(10)
        super().setup()

    def do_GET(self) -> None:
        route = urlsplit(self.path).path
        if route in ASSETS:
            name, content_type = ASSETS[route]
            self._respond(200, (WEB / name).read_bytes(), f'{content_type}; charset=utf-8')
            return
        try:
            if route == '/api/health':
                with closing(connect(self.server.database, read_only=True)) as connection:
                    connection.execute('SELECT 1 FROM workflow_runs LIMIT 1').fetchone()
                self._json(200, {'status': 'ok', 'time_wib': timestamp()})
            elif route == '/api/dashboard':
                self._json(200, dashboard(self.server.database, self.server.stream_interval))
            else:
                self._json(404, {'error': 'Endpoint tidak ditemukan.'})
        except sqlite3.Error:
            LOG.exception('service.read_failed route=%s', route)
            self._json(503, {'error': 'Penyimpanan belum dapat dibaca.'})

    def do_POST(self) -> None:
        route = urlsplit(self.path).path
        if route not in ('/api/readings', '/api/batch/run'):
            self._json(404, {'error': 'Endpoint tidak ditemukan.'})
            return
        auth = self.headers.get('Authorization', '').encode('latin-1')
        if not compare_digest(auth, b'Bearer ' + self.server.token):
            LOG.warning('service.unauthorized route=%s', route)
            self._json(401, {'error': 'Token API diperlukan.'})
            return
        if route == '/api/batch/run':
            if self.server.workflow.request_run():
                self._json(202, {'status': 'queued'})
            else:
                self._json(409, {'error': 'Sudah ada batch yang menunggu.'})
            return
        if self.headers.get_content_type() != 'application/json':
            self._json(415, {'error': 'Gunakan application/json.'})
            return
        try:
            length = int(self.headers.get('Content-Length', '0'))
        except ValueError:
            length = 0
        if length < 1:
            self._json(400, {'error': 'Isi pesan diperlukan.'})
            return
        if length > MAX_MESSAGE:
            self._json(413, {'error': 'Ukuran pesan melebihi 16 KiB.'})
            return
        try:
            payload = self.rfile.read(length).decode('utf-8')
        except (UnicodeError, TimeoutError):
            self._json(400, {'error': 'Pesan harus berupa UTF-8 yang lengkap.'})
            return
        try:
            with transaction(self.server.database) as connection:
                receipt = store_event(connection, 'stream', payload)
        except sqlite3.Error:
            LOG.exception('stream.write_failed')
            self._json(503, {'error': 'Penyimpanan belum dapat menerima pesan.'})
            return
        LOG.info('stream.received raw=%d outcome=%s reason=%s processing_ms=%.3f',
                 receipt['raw_id'], receipt['outcome'], receipt['reason'] or '-', receipt['processing_ms'])
        self._json(201, receipt)

    def _json(self, code: int, value: dict) -> None:
        self._respond(code, json.dumps(value, ensure_ascii=True).encode('utf-8'), 'application/json')

    def _respond(self, code: int, value: bytes, content_type: str) -> None:
        self.send_response(code)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(value)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy',
                         "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        try:
            self.wfile.write(value)
        except (BrokenPipeError, ConnectionResetError):
            LOG.debug('service.client_disconnected')

    def log_message(self, format_string: str, *args) -> None:
        # Aktivitas dicatat per proses. Header, token, dan payload tidak disalin ke log.
        return


def dashboard(database: Path, stream_interval: float) -> dict:
    with closing(connect(database, read_only=True)) as connection:
        connection.execute('BEGIN')
        totals = {'accepted': 0, 'invalid': 0, 'duplicate': 0}
        totals.update({row['outcome']: row['n'] for row in connection.execute(
            'SELECT outcome, count(*) AS n FROM raw_events GROUP BY outcome')})
        latest = connection.execute(
            """SELECT observed_at, temperature_c FROM measurements WHERE source = 'stream'
               ORDER BY observed_at DESC, raw_id DESC LIMIT 1""",
        ).fetchone()
        last_ingest = connection.execute(
            "SELECT received_at FROM raw_events WHERE source = 'stream' ORDER BY raw_id DESC LIMIT 1",
        ).fetchone()
        metrics = connection.execute(
            '''SELECT count(*) AS samples, round(avg(processing_ms), 3) AS avg_ms FROM (
               SELECT processing_ms FROM raw_events WHERE source = 'stream' ORDER BY raw_id DESC LIMIT 60)''',
        ).fetchone()
        minutes = rows(connection, '''SELECT minute_wib, samples, round(sum_c / samples, 3) AS avg_c,
                         min_c, max_c FROM minute_summary ORDER BY minute_wib DESC LIMIT 30''')
        daily = rows(connection, 'SELECT * FROM daily_summary ORDER BY date_wib DESC LIMIT 14')
        batch = dict(connection.execute(
            '''SELECT p.last_raw_id, p.run_id, w.finished_at,
                      (SELECT coalesce(sum(samples), 0) FROM daily_summary) AS summarized,
                      (SELECT count(*) FROM measurements WHERE raw_id > p.last_raw_id) AS pending,
                      (SELECT count(*) FROM measurements WHERE source = 'batch') AS csv_valid,
                      (SELECT count(*) FROM measurements WHERE source = 'stream') AS stream_valid
               FROM batch_progress p LEFT JOIN workflow_runs w ON w.run_id = p.run_id
               WHERE p.id = 1'''
        ).fetchone())
        runs = rows(connection, 'SELECT * FROM workflow_runs ORDER BY run_id DESC LIMIT 8')
        alerts = rows(connection, '''SELECT * FROM notifications
                        ORDER BY resolved_at IS NOT NULL, notification_id DESC LIMIT 5''')
        recent_raw = rows(connection, '''SELECT r.raw_id, r.source, r.received_at, r.payload, r.outcome,
                           r.reason, m.temperature_c, m.observed_at FROM raw_events AS r
                           LEFT JOIN measurements AS m ON m.raw_id = r.raw_id
                           ORDER BY r.raw_id DESC LIMIT 12''')
        for row in recent_raw:
            row.update(preview(row.pop('payload')))
        connection.commit()

    age = (datetime.now(WIB) - datetime.fromisoformat(last_ingest['received_at'])).total_seconds() if last_ingest else None
    return {'now_wib': timestamp(), 'live': age is not None and age <= max(30, stream_interval * 3),
            'counts': {'raw': sum(totals.values()), **totals}, 'metrics': dict(metrics),
            'latest': dict(latest) if latest else None, 'minutes': list(reversed(minutes)),
            'daily': daily, 'batch': batch, 'runs': runs, 'alerts': alerts, 'recent': recent_raw}


def rows(connection: sqlite3.Connection, sql: str) -> list[dict]:
    return [dict(row) for row in connection.execute(sql)]


def preview(payload: str) -> dict:
    try:
        data = json.loads(payload)
    except (ValueError, RecursionError):
        data = None
    if not isinstance(data, dict):
        return {'event_id': '—', 'input': 'Format tidak valid'}
    event_id = data.get('event_id')
    value, unit = data.get('temperature'), data.get('unit')
    parts = [str(item)[:18] for item in (value, unit) if isinstance(item, (str, float, int)) and item != '']
    return {'event_id': event_id[:80] if isinstance(event_id, str) else '—', 'input': ' '.join(parts) or '—'}

