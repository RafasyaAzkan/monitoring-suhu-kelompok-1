from pathlib import Path
from queue import Empty, Full, Queue
from threading import Event, Thread
from time import perf_counter
import csv
import hashlib
import io
import json
import logging
import sqlite3

from .pipeline import CSV_FIELDS, refresh_daily_batch, store_event
from .storage import history_loaded, timestamp, transaction


LOG = logging.getLogger('workflow')


class BatchWorkflow:
    def __init__(self, database: Path, source: Path, interval: float,
                 attempts: int, retry_delay: float):
        self.database = database
        self.source = source
        self.interval = interval
        self.attempts = attempts
        self.retry_delay = retry_delay
        self.requests: Queue[str] = Queue(maxsize=1)
        self.stop = Event()
        self.worker = Thread(target=self._schedule, name='batch-workflow')

    def start(self) -> None:
        with transaction(self.database) as connection:
            interrupted = connection.execute(
                "SELECT run_id FROM workflow_runs WHERE status IN ('running', 'retrying')"
            ).fetchall()
            for row in interrupted:
                self._fail(connection, row['run_id'], 'Proses sebelumnya terhenti.', None)
        self.worker.start()

    def close(self) -> None:
        self.stop.set()
        self.request_run()
        self.worker.join()

    def request_run(self) -> bool:
        try:
            self.requests.put_nowait('manual')
        except Full:
            return False
        return True

    def _schedule(self) -> None:
        trigger = 'startup'
        while not self.stop.is_set():
            try:
                self._run(trigger)
            except (OSError, sqlite3.Error):
                LOG.exception('batch.workflow_error trigger=%s', trigger)
            try:
                trigger = self.requests.get(timeout=self.interval)
            except Empty:
                trigger = 'scheduled'

    def _run(self, trigger: str) -> None:
        started = perf_counter()
        with transaction(self.database) as connection:
            run_id = connection.execute(
                "INSERT INTO workflow_runs (trigger, status, started_at) VALUES (?, 'running', ?)",
                (trigger, timestamp()),
            ).lastrowid
        LOG.info('batch.started run=%d trigger=%s', run_id, trigger)

        for attempt in range(1, self.attempts + 1):
            with transaction(self.database) as connection:
                connection.execute(
                    "UPDATE workflow_runs SET status = 'running', attempts = ? WHERE run_id = ?",
                    (attempt, run_id),
                )
            try:
                self._load(run_id, started)
                return
            except (OSError, UnicodeError, csv.Error, ValueError, sqlite3.Error) as error:
                detail = batch_error(error)
                if attempt < self.attempts:
                    LOG.warning('batch.retry run=%d attempt=%d detail=%s', run_id, attempt, detail)
                    with transaction(self.database) as connection:
                        connection.execute(
                            "UPDATE workflow_runs SET status = 'retrying', detail = ? WHERE run_id = ?",
                            (detail, run_id),
                        )
                    if not self.stop.wait(self.retry_delay):
                        continue
                    detail = 'Workflow dihentikan saat menunggu percobaan ulang.'
                with transaction(self.database) as connection:
                    self._fail(connection, run_id, detail, milliseconds(started))
                LOG.error('batch.failed run=%d attempts=%d notification=created detail=%s',
                          run_id, attempt, detail)
                return

    def _import_history(self, connection: sqlite3.Connection, run_id: int) -> None:
        """Hanya dijalankan sampai impor pertama berhasil dalam database ini."""
        file_bytes = self.source.read_bytes()
        reader = csv.DictReader(io.StringIO(file_bytes.decode('utf-8-sig'), newline=''),
                                restkey='__extra__', strict=True)
        if (not reader.fieldnames or len(reader.fieldnames) != len(CSV_FIELDS)
                or set(reader.fieldnames) != set(CSV_FIELDS)):
            raise ValueError('Header CSV harus memuat lima kolom sesuai kontrak data.')
        for record in reader:
            store_event(connection, 'batch', json.dumps(record, ensure_ascii=False),
                        run_id=run_id, csv_line=reader.line_num)
        if reader.line_num <= 1:
            raise ValueError('CSV historis belum berisi pembacaan.')
        connection.execute('INSERT INTO batch_files VALUES (?, ?)',
                           (hashlib.sha256(file_bytes).hexdigest(), run_id))

    def _load(self, run_id: int, started: float) -> None:
        with transaction(self.database) as connection:
            initial = not history_loaded(connection)
            if initial:
                self._import_history(connection, run_id)
            counts, days = refresh_daily_batch(connection, run_id)
            stage = 'Impor CSV dan rekap awal' if initial else 'Batch SQLite'
            detail = f"{stage}. {counts['accepted']} valid, {days} tanggal diperbarui."

            ended = timestamp()
            connection.execute(
                '''UPDATE workflow_runs SET status = 'success', finished_at = ?, rows_read = ?,
                   accepted = ?, duplicate = ?, invalid = ?, duration_ms = ?, detail = ? WHERE run_id = ?''',
                (ended, sum(counts.values()), counts['accepted'], counts['duplicate'], counts['invalid'],
                 milliseconds(started), detail, run_id),
            )
            resolved = connection.execute(
                'UPDATE notifications SET resolved_at = ? WHERE resolved_at IS NULL', (ended,),
            ).rowcount
        LOG.info('batch.success run=%d rows=%d accepted=%d duplicate=%d invalid=%d resolved=%d',
                 run_id, sum(counts.values()), counts['accepted'], counts['duplicate'], counts['invalid'], resolved)

    @staticmethod
    def _fail(connection: sqlite3.Connection, run_id: int, detail: str, duration: float | None) -> None:
        ended = timestamp()
        connection.execute(
            "UPDATE workflow_runs SET status = 'failed', finished_at = ?, duration_ms = ?, detail = ? WHERE run_id = ?",
            (ended, duration, detail, run_id),
        )
        connection.execute(
            'INSERT INTO notifications (run_id, created_at, message) VALUES (?, ?, ?)',
            (run_id, ended, f'Batch #{run_id} gagal. {detail}'),
        )


def milliseconds(started: float) -> float:
    return round((perf_counter() - started) * 1000, 3)


def batch_error(error: Exception) -> str:
    if isinstance(error, FileNotFoundError):
        return 'File histori.csv tidak ditemukan.'
    if isinstance(error, UnicodeError):
        return 'File histori.csv perlu dikodekan sebagai UTF-8.'
    if isinstance(error, csv.Error):
        return f'Format CSV rusak. {error}'
    if isinstance(error, sqlite3.Error):
        return f'Penyimpanan tidak dapat menyelesaikan transaksi. {error}'
    if isinstance(error, OSError):
        return 'File histori.csv tidak dapat dibaca.'
    return str(error)

