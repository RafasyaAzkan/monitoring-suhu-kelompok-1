from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic, sleep
from urllib.request import Request
import json
import logging
import secrets
import shutil
import sqlite3
import unittest

from monitoring.pipeline import QualityError, normalize
from monitoring.service import PipelineServer
from monitoring.simulator import HTTP, generate_history, new_reading, request_json, send_reading
from monitoring.storage import connect, initialize
from monitoring.workflow import BatchWorkflow


EXAMPLE = Path(__file__).resolve().parents[1] / 'data' / 'contoh.csv'


def read_dashboard(server):
    status, data = request_json(server.url, '/api/dashboard')
    if status != 200:
        raise AssertionError(f'Dashboard mengembalikan HTTP {status}.')
    return data


def wait_for(server, predicate):
    deadline = monotonic() + 7
    while monotonic() < deadline:
        data = read_dashboard(server)
        if predicate(data):
            return data
        sleep(0.025)
    raise AssertionError('Status workflow yang diharapkan belum tercapai.')


@contextmanager
def running_pipeline(batch_interval=60, *, generated=False):
    with TemporaryDirectory() as directory:
        history = Path(directory) / 'histori.csv'
        database = Path(directory) / 'test.sqlite3'
        if generated:
            generate_history(history)
        else:
            shutil.copyfile(EXAMPLE, history)
        initialize(database)
        token = secrets.token_urlsafe(32)
        flow = BatchWorkflow(database, history, batch_interval, 3, 0.12)
        with PipelineServer(0, database, token, flow, 10) as server:
            thread = Thread(target=server.serve_forever, kwargs={'poll_interval': 0.04})
            flow.start()
            thread.start()
            try:
                first = wait_for(server, lambda data: bool(data['daily']))
                yield server, history, token, first
            finally:
                server.shutdown()
                thread.join()
                flow.close()


def trigger_batch(test, server, token):
    status, result = request_json(server.url, '/api/batch/run', token=token, payload={})
    test.assertEqual((status, result['status']), (202, 'queued'))


class QualityTests(unittest.TestCase):
    def test_normalization_and_timezone(self):
        event = {**new_reading(), 'event_id': ' reading-1 ', 'observed_at': '2026-12-01T21:30:00Z',
                 'temperature': ' 77,0 ', 'unit': '°f', 'room_id': ' r01 '}
        reading = normalize(json.dumps(event))
        self.assertEqual(reading.event_id, 'reading-1')
        self.assertEqual(reading.observed_at.isoformat(), '2026-12-02T04:30:00+07:00')
        self.assertEqual(reading.temperature_c, 25)

    def test_quality_reasons(self):
        cases = [({'observed_at': '2026-12-01T21:30:00'}, 'invalid_time'),
                 ({'temperature': None}, 'missing_temperature'), ({'temperature': 'NaN'}, 'invalid_temperature'),
                 ({'temperature': True}, 'invalid_temperature'), ({'temperature': 99}, 'out_of_range'),
                 ({'unit': 'K'}, 'invalid_unit'), ({'room_id': 'R02'}, 'invalid_room')]
        for patch, reason in cases:
            with self.subTest(reason=reason, patch=patch):
                with self.assertRaisesRegex(QualityError, reason):
                    normalize(json.dumps({**new_reading(), **patch}))


class PipelineTests(unittest.TestCase):
    def test_batch_dataset_and_dashboard_assets(self):
        with running_pipeline() as (server, _, _, data):
            self.assertEqual(data['counts'], {'raw': 9, 'accepted': 5, 'invalid': 3, 'duplicate': 1})
            self.assertEqual(data['daily'], [
                {'date_wib': '2026-12-02', 'samples': 2, 'avg_c': 27, 'min_c': 25, 'max_c': 29},
                {'date_wib': '2026-12-01', 'samples': 3, 'avg_c': 26, 'min_c': 24, 'max_c': 28},
            ])
            for path, text in [('/', 'Monitoring suhu ruangan'), ('/style.css', ':root'), ('/app.js', 'fetch(')]:
                with HTTP.open(server.url + path, timeout=3) as reply:
                    self.assertEqual(reply.status, 200)
                    self.assertIn(text, reply.read().decode('utf-8'))

    def test_stream_window_including_late_event(self):
        with running_pipeline() as (server, _, token, _):
            event = {**new_reading(26), 'observed_at': '2026-12-06T15:20:55+07:00'}
            self.assertEqual(send_reading(server.url, token, event)[1]['outcome'], 'accepted')
            newer = {**new_reading(32), 'observed_at': '2026-12-06T15:21:01+07:00'}
            self.assertEqual(send_reading(server.url, token, newer)[1]['outcome'], 'accepted')
            older = {**new_reading(28), 'observed_at': '2026-12-06T15:20:01+07:00'}
            self.assertEqual(send_reading(server.url, token, older)[1]['outcome'], 'accepted')
            self.assertEqual(send_reading(server.url, token, older)[1]['outcome'], 'duplicate')
            self.assertEqual(send_reading(server.url, token,
                             {**new_reading(), 'temperature': None})[1]['outcome'], 'invalid')
            data = read_dashboard(server)
            self.assertEqual(data['minutes'][0], {'minute_wib': '2026-12-06T15:20:00+07:00',
                                                   'samples': 2, 'avg_c': 27, 'min_c': 26, 'max_c': 28})
            self.assertEqual(data['latest']['temperature_c'], 32)
            self.assertEqual(data['counts'], {'raw': 14, 'accepted': 8, 'invalid': 4, 'duplicate': 2})

    def test_parallel_replays_only_commit_one_measurement(self):
        with running_pipeline() as (server, _, token, _):
            event = new_reading()
            with ThreadPoolExecutor(max_workers=4) as pool:
                outcomes = list(pool.map(lambda _: send_reading(server.url, token, event)[1]['outcome'], range(4)))
            self.assertCountEqual(outcomes, ['accepted', 'duplicate', 'duplicate', 'duplicate'])
            self.assertEqual(read_dashboard(server)['minutes'][0]['samples'], 1)

    def test_malformed_json_is_audited(self):
        with running_pipeline() as (server, _, token, _):
            request = Request(server.url + '/api/readings', data=b'{wrong', headers={
                'Content-Type': 'application/json', 'Authorization': f'Bearer {token}'})
            with HTTP.open(request, timeout=3) as reply:
                self.assertEqual(reply.status, 201)
                self.assertEqual(json.load(reply)['reason'], 'malformed_json')
            self.assertEqual(read_dashboard(server)['recent'][0]['reason'], 'malformed_json')

    def test_interval_scheduler_and_idempotence(self):
        with running_pipeline(batch_interval=0.25) as (server, _, _, first):
            data = wait_for(server, lambda data: any(run['trigger'] == 'scheduled' and run['status'] == 'success'
                                                    for run in data['runs']))
            scheduled = next(run for run in data['runs'] if run['trigger'] == 'scheduled' and run['status'] == 'success')
            self.assertEqual(scheduled['rows_read'], 0)
            self.assertEqual(data['counts'], first['counts'])
            self.assertEqual(data['daily'], first['daily'])

    def test_retry_exhausted_notifies_then_recovers(self):
        with running_pipeline() as (server, history, token, first):
            backup = history.with_suffix('.bak')
            history.rename(backup)
            try:
                trigger_batch(self, server, token)
                retrying = wait_for(server, lambda data: data['runs'][0]['status'] == 'retrying')
                self.assertIn(retrying['runs'][0]['attempts'], (1, 2))
                failed = wait_for(server, lambda data: data['runs'][0]['status'] == 'failed')
                self.assertEqual(failed['runs'][0]['attempts'], 3)
                self.assertIsNone(failed['alerts'][0]['resolved_at'])
                self.assertEqual(failed['daily'], first['daily'])
            finally:
                backup.rename(history)
            trigger_batch(self, server, token)
            recovered = wait_for(server, lambda data: data['runs'][0]['status'] == 'success')
            self.assertIsNotNone(recovered['alerts'][0]['resolved_at'])
            self.assertEqual(recovered['counts'], first['counts'])

    def test_incomplete_csv_rolls_back_all_rows(self):
        with running_pipeline() as (server, history, token, first):
            history.write_text(EXAMPLE.read_text(encoding='utf-8') +
                               'hist-new,R01,2026-12-03T06:00:00+07:00,25,C\n"incomplete', encoding='utf-8')
            trigger_batch(self, server, token)
            data = wait_for(server, lambda data: data['runs'][0]['status'] == 'failed')
            self.assertIn('Format CSV rusak', data['runs'][0]['detail'])
            self.assertEqual(data['counts'], first['counts'])
            self.assertEqual(data['daily'], first['daily'])

    def test_token_protection_and_readonly_connection(self):
        with running_pipeline() as (server, _, _, first):
            self.assertEqual(request_json(server.url, '/api/health')[0], 200)
            self.assertEqual(request_json(server.url, '/api/readings', payload=new_reading())[0], 401)
            self.assertEqual(request_json(server.url, '/api/batch/run', token='invalid', payload={})[0], 401)
            self.assertEqual(read_dashboard(server)['counts'], first['counts'])
            with closing(connect(server.database, read_only=True)) as connection:
                with self.assertRaisesRegex(sqlite3.OperationalError, 'readonly'):
                    connection.execute('DELETE FROM raw_events')


if __name__ == '__main__':
    logging.basicConfig(level=logging.ERROR)
    unittest.main()
