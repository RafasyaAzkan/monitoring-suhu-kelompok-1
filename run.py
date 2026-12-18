from argparse import ArgumentParser
from contextlib import closing
from dataclasses import dataclass
from logging.handlers import RotatingFileHandler
from math import isfinite
from pathlib import Path
from threading import Event, Thread
from urllib.error import URLError
import logging
import os
import secrets
import sys
import tomllib

from monitoring.service import PipelineServer
from monitoring.simulator import generate_history, new_reading, request_json, send_reading, stream
from monitoring.storage import connect, history_loaded, initialize
from monitoring.workflow import BatchWorkflow


ROOT = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Settings:
    port: int
    data_dir: Path
    stream_interval: float
    batch_interval: float
    retry_attempts: int
    retry_delay: float

    @property
    def url(self) -> str:
        return f'http://127.0.0.1:{self.port}'

    @property
    def history(self) -> Path:
        return self.data_dir / 'histori.csv'


def options() -> tuple[str, Settings]:
    parser = ArgumentParser(description='Pipeline batch dan streaming untuk suhu Ruang 01.')
    parser.add_argument('command', choices=('demo', 'serve', 'generate', 'simulate', 'batch', 'quality'))
    parser.add_argument('--config', type=Path, default=ROOT / 'config.toml')
    parser.add_argument('--port', type=int)
    parser.add_argument('--data-dir', type=Path)
    parser.add_argument('--stream-interval', type=float, metavar='DETIK')
    parser.add_argument('--batch-interval', type=float, metavar='DETIK')
    parser.add_argument('--retry-attempts', type=int)
    parser.add_argument('--retry-delay', type=float, metavar='DETIK')
    args = parser.parse_args()
    try:
        with args.config.open('rb') as handle:
            data = tomllib.load(handle)
        values = vars(args)
        for key in ('port', 'data_dir', 'stream_interval', 'batch_interval', 'retry_attempts', 'retry_delay'):
            if values[key] is not None:
                data[key] = values[key]
        data['data_dir'] = ROOT / Path(data['data_dir'])
        settings = Settings(**data)
        if type(settings.port) is not int or not 1 <= settings.port <= 65535:
            raise ValueError('Port harus berupa bilangan bulat 1–65535.')
        if type(settings.retry_attempts) is not int or settings.retry_attempts < 1:
            raise ValueError('Jumlah percobaan minimal satu.')
        for value in (settings.stream_interval, settings.batch_interval, settings.retry_delay):
            if isinstance(value, bool) or not isfinite(value) or value <= 0:
                raise ValueError('Interval dan jeda retry harus lebih dari nol.')
    except (KeyError, OSError, TypeError, ValueError) as error:
        parser.error(str(error))
    return args.command, settings


def api_token(directory: Path, *, create: bool) -> str:
    secret = os.getenv('PID_API_TOKEN')
    if secret is None:
        path = directory / 'api.token'
        if create:
            try:
                descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            except FileExistsError:
                pass
            else:
                with os.fdopen(descriptor, 'w', encoding='ascii') as handle:
                    handle.write(secrets.token_urlsafe(32))
        secret = path.read_text(encoding='ascii').strip()
    if not 24 <= len(secret) <= 128 or not all('!' <= char <= '~' for char in secret):
        raise ValueError('Token API harus berisi 24–128 karakter ASCII tanpa spasi.')
    return secret


def log_to(directory: Path, filename: str) -> None:
    file_handler = RotatingFileHandler(directory / filename, maxBytes=1_000_000,
                                       backupCount=2, encoding='utf-8')
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s %(message)s',
                        handlers=[file_handler, logging.StreamHandler()])


def serve(settings: Settings, token: str, *, demo: bool) -> None:
    database = settings.data_dir / 'suhu.sqlite3'
    initialize(database)
    if demo:
        with closing(connect(database, read_only=True)) as connection:
            needs_history = not history_loaded(connection)
        if needs_history:
            generate_history(settings.history)
            print(f'Sumber impor awal: {settings.history}', flush=True)
    workflow = BatchWorkflow(database, settings.history, settings.batch_interval,
                             settings.retry_attempts, settings.retry_delay)
    stop = Event()
    with PipelineServer(settings.port, database, token, workflow, settings.stream_interval) as server:
        workflow.start()
        producer = None
        if demo:
            producer = Thread(target=stream, args=(server.url, token, settings.stream_interval, stop),
                              name='sensor-simulator')
            producer.start()
        print(f'Dashboard suhu Ruang 01: {server.url}/', flush=True)
        try:
            server.serve_forever()
        finally:
            stop.set()
            workflow.close()
            if producer:
                producer.join()


def send_quality_examples(url: str, token: str) -> bool:
    fahrenheit = {**new_reading(), 'temperature': '77,0', 'unit': 'F'}
    cases = (
        ('Fahrenheit dan koma desimal', fahrenheit, 'accepted'),
        ('Pesan yang sama dikirim ulang', fahrenheit, 'duplicate'),
        ('Suhu kosong', {**new_reading(), 'temperature': None}, 'invalid'),
        ('Suhu di luar rentang', new_reading(99), 'invalid'),
    )
    passed = True
    for label, payload, expected in cases:
        status, result = send_reading(url, token, payload)
        print(f'{label}: HTTP {status} {result}')
        passed = passed and status == 201 and result.get('outcome') == expected
    return passed


def main() -> int:
    command, settings = options()
    try:
        if command in ('demo', 'serve', 'generate'):
            settings.data_dir.mkdir(parents=True, exist_ok=True)
        if command == 'generate':
            created = generate_history(settings.history)
            print(f'Histori {"dibuat" if created else "ditemukan"} di {settings.history}', flush=True)
            return 0
        token = api_token(settings.data_dir, create=command in ('demo', 'serve'))
        if command in ('demo', 'serve', 'simulate'):
            log_to(settings.data_dir, 'simulator.log' if command == 'simulate' else 'pipeline.log')
        if command in ('demo', 'serve'):
            serve(settings, token, demo=command == 'demo')
        elif command == 'simulate':
            stream(settings.url, token, settings.stream_interval, Event())
        elif command == 'batch':
            status, result = request_json(settings.url, '/api/batch/run', token=token, payload={})
            print(f'HTTP {status} {result}')
            return 0 if status == 202 else 1
        elif command == 'quality':
            return 0 if send_quality_examples(settings.url, token) else 1
    except KeyboardInterrupt:
        print('\nProses dihentikan.')
    except (OSError, ValueError, URLError) as error:
        print(f'Operasi gagal: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
