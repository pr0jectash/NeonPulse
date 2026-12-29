"""Codexのプロトコル・仕様変更・間隔・非同期取得・プロセス回収を検証する。"""

import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import json
from pathlib import Path
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import tests  # discover -s testsの場合も、実アカウントへの通信を無効にする。
from PySide6.QtCore import QThread, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.chat_gpt_poller import ChatGptPoller
from core.monitor_manager import MonitorManager
from monitors.chat_gpt_monitor import ChatGptMonitor, normalize_limits
from monitors.codex_usage_reader import CodexUsageError, CodexUsageReader, find_codex

APP = QApplication.instance() or QApplication([])


def quota(used=25, reset=2000, duration=300):
    return {"usedPercent": used, "resetsAt": reset, "windowDurationMins": duration}


def payload(used=25, reset=2000):
    bucket = {"limitId": "codex", "primary": quota(used, reset),
              "secondary": quota(40, 100000, 10080)}
    return {"rateLimits": bucket, "rateLimitsByLimitId": {"codex": bucket}}


def fake_reader(response=None):
    return SimpleNamespace(read=Mock(return_value=(response or payload(), "test-account")),
                           close=Mock(), resume=Mock(), version="codex-cli test")


class NormalizationTests(unittest.TestCase):
    def test_multi_bucket_swapped_periods_and_unknown_additions(self):
        raw = payload()
        bucket = raw["rateLimitsByLimitId"]["codex"]
        bucket["primary"], bucket["secondary"] = bucket["secondary"], bucket["primary"]
        bucket["newField"] = "ignored"
        raw["rateLimitsByLimitId"]["another"] = {"primary": quota(10, 5000, 60)}
        data = normalize_limits(raw)
        self.assertEqual(data["five_hour"]["remaining_percent"], 75)
        self.assertEqual(data["weekly"]["remaining_percent"], 60)
        self.assertEqual(data["limits_by_id"]["another"]["windows"][0]["duration_minutes"], 60)

    def test_legacy_null_windows_and_missing_selected_bucket(self):
        self.assertEqual(normalize_limits({"rateLimits": payload()["rateLimits"]})["five_hour"]["used_percent"], 25)
        empty = normalize_limits({"rateLimits": {"primary": None, "secondary": None}})
        self.assertIsNone(empty["five_hour"])
        self.assertTrue(empty["selected_limit_available"])
        other = normalize_limits(payload(), "not-returned")
        self.assertFalse(other["selected_limit_available"])
        self.assertIsNone(other["five_hour"])

    def test_unknown_duration_and_missing_reset_preserve_known_percentage(self):
        data = normalize_limits({"rateLimits": {"primary": {"usedPercent": 101}}})
        window = data["limits_by_id"]["codex"]["windows"][0]
        self.assertEqual(window["remaining_percent"], 0)
        self.assertIsNone(window["resets_at"])
        self.assertIsNone(data["five_hour"])

    def test_invalid_fields_are_not_reported_as_empty_or_zero(self):
        cases = [{}, {"rateLimitsByLimitId": []}, {"rateLimits": {}},
                 {"rateLimits": {"limitId": [], "primary": None}},
                 {"rateLimits": {"primary": {"usedPercent": True}}},
                 {"rateLimits": {"primary": quota(-1)}},
                 {"rateLimits": {"primary": quota(float("nan"))}},
                 {"rateLimits": {"primary": quota(10**1000)}},
                 {"rateLimits": {"primary": quota(reset="tomorrow")}},
                 {"rateLimits": {"primary": quota(duration=0)}}]
        for raw in cases:
            with self.subTest(raw=str(raw)[:100]), self.assertRaises(CodexUsageError) as error:
                normalize_limits(raw)
            self.assertEqual(error.exception.status, "UNSUPPORTED_SCHEMA")


class MonitorTests(unittest.TestCase):
    def setUp(self):
        self.now, self.wall = [0], [1000]
        self.reader = fake_reader()
        self.monitor = ChatGptMonitor(self.reader, enabled=True, clock=lambda: self.now[0],
                                      wall_clock=lambda: self.wall[0], retry_seconds=60, max_retry_seconds=120)

    def test_read_is_cache_only_and_snapshot_cannot_mutate_cache(self):
        self.assertEqual(self.monitor.read()["status"], "NOT_FETCHED")
        self.reader.read.assert_not_called()
        self.monitor.refresh()
        self.now[0], self.wall[0] = 10, 1010
        first = self.monitor.read()
        self.assertEqual(first["five_hour"]["reset_in_seconds"], 990)
        first["five_hour"]["remaining_percent"] = -99
        self.assertEqual(self.monitor.read()["five_hour"]["remaining_percent"], 75)
        self.reader.read.assert_called_once()
        self.assertNotIn("test-account", str(first))

    def test_polling_interval_and_local_countdown_do_not_fetch_every_second(self):
        self.assertTrue(self.monitor.poll_due())
        self.monitor.refresh()
        for second in (1, 10, 299):
            self.now[0] = second
            self.assertFalse(self.monitor.poll_due())
            self.monitor.read()
        self.now[0] = 300
        self.assertTrue(self.monitor.poll_due())
        self.reader.read.assert_called_once()

    def test_crossed_reset_refetches_once_without_inventing_full_allowance(self):
        self.reader.read.return_value = (payload(99, 1005), "test-account")
        self.monitor.refresh()
        self.wall[0], self.now[0] = 1006, 6
        self.assertTrue(self.monitor.poll_due())
        self.monitor.refresh()  # サービス側がまだ古いリセット時刻を返しても連続取得しない。
        self.assertFalse(self.monitor.poll_due())
        self.assertEqual(self.monitor.read()["five_hour"]["remaining_percent"], 1)

    def test_failures_keep_last_good_data_backoff_and_mark_stale(self):
        self.monitor.poll_seconds = 30  # このテストでは60→120秒のバックオフを個別に確認する。
        self.monitor.refresh()
        self.reader.read.side_effect = CodexUsageError("TIMEOUT")
        self.now[0] = 300
        failed = self.monitor.refresh()
        self.assertEqual(failed["status"], "TIMEOUT")
        self.assertEqual(failed["five_hour"]["remaining_percent"], 75)
        self.assertFalse(failed["available"])
        self.now[0] = 359
        self.assertFalse(self.monitor.poll_due())
        self.now[0] = 360
        self.assertTrue(self.monitor.poll_due())
        self.monitor.refresh()
        self.now[0] = 479
        self.assertFalse(self.monitor.poll_due())
        self.now[0] = 900
        self.assertTrue(self.monitor.read()["stale"])
        self.reader.read.side_effect = None
        self.reader.read.return_value = (payload(5), "another-account")
        recovered = self.monitor.refresh()
        self.assertEqual(recovered["status"], "ONLINE")
        self.assertEqual(recovered["five_hour"]["remaining_percent"], 95)

    def test_three_real_failures_trigger_caution_and_poll_interval_is_respected(self):
        self.monitor.refresh()
        self.reader.read.side_effect = CodexUsageError("TIMEOUT")
        for index, second in enumerate((300, 600, 900), start=1):
            self.now[0] = second
            self.assertTrue(self.monitor.poll_due())
            result = self.monitor.refresh()
            self.assertEqual(result["consecutive_failures"], index)
            self.assertEqual(result["maintenance_required"], index >= 3)
            for _ in range(10):
                self.assertEqual(self.monitor.read()["consecutive_failures"], index)
            self.now[0] = second + 299
            self.assertFalse(self.monitor.poll_due())
        self.assertEqual(self.reader.read.call_count, 4)
        self.reader.read.side_effect = None
        result = self.monitor.refresh()
        self.assertEqual(result["consecutive_failures"], 0)
        self.assertFalse(result["maintenance_required"])

    def test_schema_change_retains_old_values_and_auth_failure_clears_them(self):
        self.monitor.refresh()
        self.reader.read.return_value = ({"changedSchema": {}}, "test-account")
        self.assertEqual(self.monitor.refresh()["status"], "UNSUPPORTED_SCHEMA")
        self.assertIsNotNone(self.monitor.read()["updated_at"])
        self.reader.read.side_effect = CodexUsageError("AUTH_REQUIRED")
        self.assertIsNone(self.monitor.refresh()["five_hour"])
        self.assertIsNone(self.monitor.read()["updated_at"])

    def test_disabled_monitor_never_connects(self):
        monitor = ChatGptMonitor(self.reader, enabled=False)
        self.assertFalse(monitor.poll_due())
        self.assertEqual(monitor.refresh()["status"], "DISABLED")
        self.reader.read.assert_not_called()


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)

    def cli(self, mode="normal"):
        """標準入出力で応答する偽Codex。実アカウントやネットワークを使わない。"""
        path = Path(self.directory.name) / mode
        source = f'''#!{sys.executable}
import json, sys, time
if '--version' in sys.argv:
    print('codex-cli fake-test')
    sys.exit()
mode = {mode!r}
for line in sys.stdin:
    message = json.loads(line)
    method = message.get('method')
    if 'id' not in message:
        continue
    result = {{}}
    if method == 'account/read':
        result = {{'account': None if mode == 'no_auth' else {{'type': 'apiKey' if mode == 'api_key' else 'chatgpt'}}}}
    elif method == 'account/rateLimits/read':
        if mode == 'timeout':
            time.sleep(5)
        if mode == 'malformed':
            print('not-json', flush=True)
            continue
        if mode in ('changed_method', 'auth_error'):
            print(json.dumps({{'id': message['id'], 'error': {{'code': -32601 if mode == 'changed_method' else 401, 'message': 'unauthorized SECRET-TEST-VALUE'}}}}), flush=True)
            continue
        print(json.dumps({{'method': 'account/rateLimits/updated', 'params': {{}}}}), flush=True)
        result = {payload()!r}
    print(json.dumps({{'id': message['id'], 'result': result}}), flush=True)
'''
        path.write_text(source)
        path.chmod(0o700)
        return str(path)

    def test_handshake_notifications_reused_process_and_close_resume(self):
        reader = CodexUsageReader(self.cli(), timeout=1)
        self.addCleanup(reader.close)
        raw, identity = reader.read()
        self.assertEqual(normalize_limits(raw)["weekly"]["remaining_percent"], 60)
        self.assertIsNone(identity)
        process = reader._process
        reader.read()
        self.assertIs(reader._process, process)
        self.assertEqual(reader.version, "codex-cli fake-test")
        reader.close()
        self.assertIsNotNone(process.poll())
        with self.assertRaises(CodexUsageError) as error:
            reader.read()
        self.assertEqual(error.exception.status, "CANCELLED")
        reader.resume()
        reader.read()
        self.assertIsNot(reader._process, process)

    def test_no_auth_api_key_schema_timeout_and_sanitized_errors(self):
        cases = {'no_auth': 'AUTH_REQUIRED', 'api_key': 'UNSUPPORTED_AUTH',
                 'changed_method': 'UNSUPPORTED_SCHEMA', 'auth_error': 'AUTH_REQUIRED',
                 'malformed': 'UNSUPPORTED_SCHEMA', 'timeout': 'TIMEOUT'}
        for mode, expected in cases.items():
            with self.subTest(mode=mode):
                reader = CodexUsageReader(self.cli(mode), timeout=.15)
                with self.assertRaises(CodexUsageError) as error:
                    reader.read()
                self.assertEqual(error.exception.status, expected)
                self.assertNotIn('SECRET', str(error.exception))
                self.assertIsNone(reader._process)

    def test_cancelling_inflight_request_reaps_child_and_blocks_new_start(self):
        reader = CodexUsageReader(self.cli('timeout'), timeout=3)
        monitor = ChatGptMonitor(reader, enabled=True)
        poller = ChatGptPoller(monitor)
        self.addCleanup(poller.stop)
        poller.tick()
        deadline = time.monotonic() + 1
        process = None
        while time.monotonic() < deadline:
            process = reader._process
            if process is not None and 'app-server' in process.args:
                break
            time.sleep(.005)
        self.assertIsNotNone(process)
        started = time.monotonic()
        poller.stop()
        self.assertLess(time.monotonic() - started, 1)
        self.assertFalse(poller._thread.is_alive())
        self.assertIsNotNone(process.poll())
        self.assertIsNone(reader._process)
        self.assertTrue(reader._cancelled)
        self.assertEqual(monitor.read()['status'], 'NOT_FETCHED')

    def test_missing_cli_and_extension_fallback_without_version_pin(self):
        with patch('monitors.codex_usage_reader.shutil.which', return_value=None):
            with self.assertRaises(CodexUsageError) as error:
                find_codex('/missing/codex')
            self.assertEqual(error.exception.status, 'CLI_NOT_FOUND')
            folder = Path(self.directory.name) / '.vscode/extensions/openai.chatgpt-new/bin/linux-x86_64'
            folder.mkdir(parents=True)
            binary = folder / 'codex'
            binary.write_text('')
            binary.chmod(0o700)
            with patch('monitors.codex_usage_reader.Path.home', return_value=Path(self.directory.name)), \
                 patch('monitors.codex_usage_reader.platform.machine', return_value='x86_64'), \
                 patch('monitors.codex_usage_reader.platform.system', return_value='Linux'):
                self.assertEqual(find_codex(), str(binary))


class WorkerTests(unittest.TestCase):
    def test_slow_fetch_does_not_block_gui_or_create_duplicate_workers(self):
        gate = threading.Event()
        reader = fake_reader()
        reader.read.side_effect = lambda: (gate.wait(1), (payload(), 'account'))[1]
        monitor = ChatGptMonitor(reader, enabled=True)
        poller = ChatGptPoller(monitor)
        self.addCleanup(poller.stop)
        received, gui_ticks = [], []
        poller.updated.connect(received.append)
        timer = QTimer()
        timer.setInterval(5)
        timer.timeout.connect(lambda: gui_ticks.append(True))
        timer.start()
        self.addCleanup(timer.stop)
        started = time.monotonic()
        poller.tick()
        self.assertLess(time.monotonic() - started, .1)
        thread = poller._thread
        poller.tick()
        self.assertIs(poller._thread, thread)
        QTest.qWait(40)
        self.assertTrue(gui_ticks)
        self.assertFalse(received)
        gate.set()
        thread.join(timeout=1)
        APP.processEvents()
        self.assertEqual(received[-1]['status'], 'ONLINE')
        self.assertEqual(len(poller.findChildren(QTimer)), 0)
        poller.stop()
        poller.start()
        reader.resume.assert_called_once()

    def test_manager_routes_updates_in_gui_thread_and_uses_one_sensor_timer(self):
        manager = MonitorManager()
        self.addCleanup(manager.close)
        reader = fake_reader()
        manager.chat_gpt_monitor = ChatGptMonitor(reader, enabled=True)
        manager.chat_gpt_poller.monitor = manager.chat_gpt_monitor
        received_threads, statuses = [], []
        manager.chat_gpt_updated.connect(lambda data: (received_threads.append(QThread.currentThread()), statuses.append(data['status'])))
        manager.start()
        manager.chat_gpt_poller._thread.join(timeout=1)
        APP.processEvents()
        self.assertIn('ONLINE', statuses)
        self.assertTrue(all(thread == APP.thread() for thread in received_threads))
        self.assertEqual(len(manager.findChildren(QTimer)), 1)
        manager.stop()
        self.assertFalse(manager.chat_gpt_poller._thread.is_alive())
        manager._chat_gpt_received({'status': 'LATE'})
        self.assertNotIn('LATE', statuses)


if __name__ == '__main__':
    unittest.main()
