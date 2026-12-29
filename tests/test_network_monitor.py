"""共通基準更新・CPU時間・送受信速度・機器再接続・履歴と描画を検証する。"""

import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from collections import namedtuple
import math
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from PySide6.QtCore import QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication

from config.theme import NETWORK_DOWNLOAD_COLOR, NETWORK_UPLOAD_COLOR
from core.monitor_manager import MonitorManager
from widgets.render_cache import render_cache
from history.history_buffer import HistoryBuffer
from monitors.monitor_base import MonitorBase
from monitors.cpu_monitor import CpuMonitor
from monitors.network_monitor import NetworkMonitor
from panels.main_window import MainWindow
from panels.network_panel import NetworkPanel
from utils.formatter import format_rate


APP = QApplication.instance() or QApplication([])
CpuTimes = namedtuple("CpuTimes", "user nice system idle iowait irq softirq steal guest guest_nice")


def cpu_time(user, idle, guest=0):
    return CpuTimes(user, 0, 0, idle, 0, 0, 0, 0, guest, 0)


def nic(rx, tx):
    return SimpleNamespace(bytes_recv=rx, bytes_sent=tx)


class CounterMonitor(MonitorBase):
    def read(self):
        return {}


class CounterTests(unittest.TestCase):
    def test_drop_rebases_each_counter_and_preserves_large_integer_precision(self):
        monitor = CounterMonitor()
        self.assertIsNone(monitor.counter_deltas("disk", {"read": 1000, "write": 50}))
        self.assertEqual(monitor.counter_deltas("disk", {"read": 200, "write": 70}), {"read": 0, "write": 20})
        self.assertEqual(monitor.counter_deltas("disk", {"read": 250, "write": 80}), {"read": 50, "write": 10})
        monitor.counter_deltas("large", {"bytes": 2**64})
        self.assertEqual(monitor.counter_deltas("large", {"bytes": 2**64 + 7}), {"bytes": 7})

    def test_snapshots_are_copied_and_disappearing_devices_are_forgotten(self):
        monitor = CounterMonitor()
        values = {"bytes": 1000}
        monitor.counter_deltas("nic", values)
        values["bytes"] = 10000
        self.assertEqual(monitor.counter_deltas("nic", {"bytes": 1100}), {"bytes": 100})
        monitor.retain_baselines(set())
        self.assertIsNone(monitor.counter_deltas("nic", {"bytes": 99999}))
        self.assertIsNone(monitor.counter_deltas("nic", {"bytes": float("nan")}))
        self.assertIsNone(monitor.counter_deltas("nic", {"bytes": 100000}))

    def test_cpu_uses_common_rebase_and_keeps_negative_temperature(self):
        monitor = CpuMonitor()
        self.assertIsInstance(monitor, MonitorBase)
        frames = [[cpu_time(100, 200), cpu_time(100, 200)],
                  [cpu_time(102, 208), cpu_time(108, 202)],
                  [cpu_time(20, 210), cpu_time(110, 210)],
                  [cpu_time(25, 215), cpu_time(112, 218)]]
        with patch("monitors.cpu_monitor.psutil.cpu_times", side_effect=frames), \
             patch.object(monitor, "_get_temperature", return_value=-4), \
             patch.object(monitor, "_get_frequency", return_value=4200), \
             patch.object(monitor, "_get_load_average", return_value=(1, 2, 3)):
            self.assertEqual(monitor.read()["per_cpu"], [0, 0])
            second = monitor.read()
            self.assertEqual(second["per_cpu"], [20, 80])
            self.assertEqual(second["usage"], 50)
            self.assertEqual(second["temperature"], -4)
            self.assertEqual(monitor.read()["per_cpu"], [0, 20])
            self.assertEqual(monitor.read()["per_cpu"], [50, 20])

    def test_cpu_guest_time_is_not_counted_twice_and_removed_cores_are_forgotten(self):
        monitor = CpuMonitor()
        with patch("monitors.cpu_monitor.psutil.cpu_times", side_effect=[
                [cpu_time(100, 100, 50), cpu_time(1, 1)],
                [cpu_time(110, 110, 55)],
                [cpu_time(120, 120, 60), cpu_time(9999, 9999)]]):
            self.assertEqual(monitor._get_usage(), [0, 0])
            self.assertEqual(monitor._get_usage(), [50])
            self.assertEqual(monitor._get_usage(), [50, 0])


class NetworkMonitorTests(unittest.TestCase):
    def test_speed_elapsed_time_drop_and_next_interval(self):
        monitor = NetworkMonitor(clock=iter([0, 2, 3, 4]).__next__)
        with patch("monitors.network_monitor.psutil.net_io_counters", side_effect=[
                {"eth0": nic(1000, 200), "lo": nic(999999, 999999)},
                {"eth0": nic(1200, 250)}, {"eth0": nic(100, 270)}, {"eth0": nic(150, 300)}]) as read:
            self.assertIsNone(monitor.read()["download_bps"])
            second = monitor.read()
            self.assertEqual(second["interfaces"], ("eth0",))
            self.assertEqual((second["download_bps"], second["upload_bps"]), (100, 25))
            third = monitor.read()
            self.assertEqual((third["download_bps"], third["upload_bps"]), (0, 20))
            self.assertEqual(monitor.read()["download_bps"], 50)
            read.assert_called_with(pernic=True, nowrap=False)

    def test_new_removed_and_reconnected_interfaces_do_not_spike(self):
        monitor = NetworkMonitor(clock=iter(range(5)).__next__)
        with patch("monitors.network_monitor.psutil.net_io_counters", side_effect=[
                {"eth0": nic(100, 100)},
                {"eth0": nic(200, 120), "wlan0": nic(900000, 900000)},
                {}, {"wlan0": nic(999999, 999999)}, {"wlan0": nic(1000049, 1000009)}]):
            monitor.read()
            self.assertEqual(monitor.read()["download_bps"], 100)
            self.assertIsNone(monitor.read()["download_bps"])
            self.assertIsNone(monitor.read()["download_bps"])
            data = monitor.read()
            self.assertEqual((data["download_bps"], data["upload_bps"]), (50, 10))

    def test_selected_interface_failure_recovery_and_same_timestamp(self):
        monitor = NetworkMonitor(interfaces=("lo",), clock=iter([0, 0, 1, 2, 3, 4]).__next__)
        with patch("monitors.network_monitor.psutil.net_io_counters", side_effect=[
                {"lo": nic(100, 100), "eth0": nic(100000, 100000)},
                {"lo": nic(200, 200)}, {"lo": nic(400, 400)}, OSError(),
                {"lo": nic(1000, 1000)}, {"lo": nic(1100, 1050)}]):
            self.assertEqual(monitor.read()["interfaces"], ("lo",))
            self.assertIsNone(monitor.read()["download_bps"])
            self.assertEqual(monitor.read()["download_bps"], 300)
            self.assertIsNone(monitor.read()["download_bps"])
            self.assertIsNone(monitor.read()["download_bps"])
            self.assertEqual(monitor.read()["download_bps"], 100)


class NetworkDisplayTests(unittest.TestCase):
    def tearDown(self):
        for window in APP.topLevelWidgets():
            window.close()
        APP.processEvents()

    def test_both_colored_series_scale_cache_and_missing_interval(self):
        panel = NetworkPanel()
        panel.resize(327, 360)
        download, upload = HistoryBuffer(), HistoryBuffer()
        for timestamp in range(61):
            download.append(None if timestamp == 20 else 1024 * (50 + 20 * math.sin(timestamp / 6)), timestamp)
            upload.append(1024 * (20 + 10 * math.cos(timestamp / 8)), timestamp)
        data = {"interfaces": ("eth0",), "download_bps": 1024**2, "upload_bps": 1024,
                "timestamp": 60, "download_history": download.snapshot(60), "upload_history": upload.snapshot(60)}
        panel.update_data(data)
        panel.show()
        APP.processEvents()
        self.assertEqual(panel.main_view.download_label.value_label.text(), "1.0 MiB/s")
        self.assertEqual(panel.main_view.upload_label.value_label.text(), "1.0 KiB/s")
        graph = panel.traffic_view.history_graph
        self.assertGreaterEqual(graph._maximum, 70 * 1024)
        key = graph._plot.cacheKey()
        panel.grab()
        self.assertEqual(graph._plot.cacheKey(), key)
        image = graph._plot.toImage()
        for color in (NETWORK_DOWNLOAD_COLOR, NETWORK_UPLOAD_COLOR):
            self.assertTrue(any(image.pixelColor(x, y).name() == QColor(color).name()
                                for y in range(image.height()) for x in range(image.width())))
        self.assertEqual(panel.findChildren(QTimer), [])
        self.assertLessEqual(render_cache.used_bytes, render_cache.max_bytes)
        panel.update_data({"download_bps": None, "upload_bps": None})
        self.assertEqual(panel.main_view.download_label.value_label.text(), "—")

    def test_manager_records_both_histories_once_with_same_timestamp(self):
        manager = MonitorManager()
        received = []
        manager.network_updated.connect(received.append)
        with patch.object(manager.cpu_monitor, "read", return_value={"usage": 0}), \
             patch.object(manager.network_monitor, "read", side_effect=[
                 {"timestamp": 0, "download_bps": 100, "upload_bps": 50},
                 {"timestamp": 61, "download_bps": 200, "upload_bps": 80}]):
            manager.update_all()
            manager.update_all()
        self.assertEqual(len(received[0]["download_history"]), 1)
        self.assertEqual([sample.value for sample in received[1]["download_history"]], [200])
        self.assertEqual([sample.value for sample in received[1]["upload_history"]], [80])
        self.assertEqual(received[1]["download_history"][0].timestamp, received[1]["upload_history"][0].timestamp)

    def test_window_routes_network_signal_and_keeps_size(self):
        window = MainWindow()
        window.show()
        APP.processEvents()
        self.assertEqual((window.width(), window.height()), (1920, 720))
        self.assertEqual((window.network_panel.width(), window.network_panel.height()), (326, 360))
        window.monitor_manager.network_updated.emit({"interfaces": ("eth0",), "download_bps": 1024, "upload_bps": 2048})
        self.assertEqual(window.network_panel.main_view.download_label.value_label.text(), "1.0 KiB/s")
        self.assertEqual(window.network_panel.main_view.upload_label.value_label.text(), "2.0 KiB/s")
        self.assertEqual(window.network_panel.findChildren(QTimer), [])
        window.close()
        self.assertFalse(window.monitor_manager.timer.isActive())

    def test_rate_units(self):
        self.assertEqual(format_rate(0), "0.0 B/s")
        self.assertEqual(format_rate(1024), "1.0 KiB/s")
        self.assertEqual(format_rate(1024**2), "1.0 MiB/s")
        self.assertEqual(format_rate(None), "—")


if __name__ == "__main__":
    unittest.main()
