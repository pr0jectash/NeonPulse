"""Systemの取得・日時表示・Timer状態・全画面への接続を画面なしで検証する。"""

import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from datetime import datetime, timedelta, timezone
import unittest
from unittest.mock import mock_open, patch

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from core.monitor_manager import MonitorManager
from widgets.render_cache import render_cache
from monitors.system_monitor import SystemMonitor
from panels.main_window import MainWindow
from panels.system_panel import SystemPanel
from widgets.meters.circular_01 import Circular01


APP = QApplication.instance() or QApplication([])


class SystemMonitorTests(unittest.TestCase):
    def test_uptime_uses_os_value_even_if_wall_clock_changes(self):
        monitor = SystemMonitor()
        with patch("builtins.open", mock_open(read_data="90061.25 180122.50\n")), \
             patch("monitors.system_monitor.time.time", return_value=1):
            data = monitor.read()
        self.assertEqual(data["uptime_seconds"], 90061.25)
        self.assertIsNotNone(data["current_time"].tzinfo)
        self.assertNotIn("status", data)  # 監視状態はTimerを管理するCoreの担当。

    def test_fallback_and_missing_uptime(self):
        with patch("monitors.system_monitor.psutil.boot_time", return_value=100):
            monitor = SystemMonitor()
        with patch("builtins.open", side_effect=OSError), \
             patch("monitors.system_monitor.time.time", return_value=160):
            self.assertEqual(monitor.read()["uptime_seconds"], 60)
        with patch("monitors.system_monitor.psutil.boot_time", side_effect=OSError):
            missing = SystemMonitor()
        with patch("builtins.open", mock_open(read_data="invalid")):
            self.assertIsNone(missing.read()["uptime_seconds"])


class SystemDisplayTests(unittest.TestCase):
    def test_date_rollover_uptime_days_and_partial_pause_notification(self):
        panel = SystemPanel()
        panel.resize(634, 144)
        before = datetime(2026, 10, 12, 23, 59, 59, tzinfo=timezone(timedelta(hours=9)))
        panel.update_data({"current_time": before, "uptime_seconds": 90061, "status": "ONLINE"})
        view = panel.main_view
        self.assertEqual(view.time_label.text(), "23:59:59")
        self.assertEqual(view.date_label.text(), "2026.10.12")
        self.assertEqual(panel.status_view.uptime_label.text(), "UPTIME / 01d 01:01:01")
        panel.update_data({"current_time": before + timedelta(seconds=1)})
        self.assertEqual(view.time_label.text(), "00:00:00")
        self.assertEqual(view.date_label.text(), "2026.10.13")
        panel.update_data({"status": "PAUSED"})
        self.assertIn("PAUSED", panel.status_view.status_label.text())
        self.assertEqual(view.time_label.text(), "00:00:00")
        self.assertEqual(panel.status_view.uptime_label.text(), "UPTIME / 01d 01:01:01")
        panel.update_data({"current_time": None, "uptime_seconds": None})
        self.assertEqual(view.time_label.text(), "--:--:--")
        self.assertIn("—", panel.status_view.uptime_label.text())
        # センサーTimerは持たず、名前のPを明滅させるTimerが1つだけ。
        self.assertEqual(len(panel.findChildren(QTimer)), 1)
        self.assertFalse(view.title_label._timer.isActive())
        panel.close()

    def test_manager_shares_sensor_timer_and_emits_paused_and_online(self):
        manager = MonitorManager()
        received = []
        manager.system_updated.connect(received.append)
        fixed = {"current_time": datetime.now().astimezone(), "uptime_seconds": 123}
        with patch.object(manager.cpu_monitor, "read", return_value={"usage": 20}), \
             patch.object(manager.system_monitor, "read", side_effect=lambda: fixed.copy()) as read:
            try:
                manager.start()
                self.assertEqual(received[-1]["status"], "ONLINE")
                self.assertEqual(received[-1]["uptime_seconds"], 123)
                manager.stop()
                self.assertEqual(received[-1], {"status": "PAUSED"})
                self.assertFalse(manager.timer.isActive())
                manager.start()
                self.assertEqual(received[-1]["status"], "ONLINE")
                self.assertEqual(read.call_count, 2)
                self.assertEqual(len(manager.findChildren(QTimer)), 1)
            finally:
                manager.stop()

    def test_full_window_keeps_allocated_regions_and_static_frame_cache(self):
        window = MainWindow()
        try:
            window.show()
            APP.processEvents()
            self.assertEqual((window.width(), window.height()), (1920, 720))
            panel = window.system_panel
            self.assertEqual((panel.width(), panel.height()), (634, 144))
            self.assertEqual((window.cpu_panel.width(), window.cpu_panel.height()), (634, 576))
            self.assertIn("ONLINE", panel.status_view.status_label.text())
            self.assertEqual(len(window.findChildren(Circular01)), 1)
            self.assertEqual(len(panel.findChildren(QTimer)), 1)
            frame_key = panel._background.cacheKey()
            # CPUも共通のパネル枠を再利用し、値や回転だけでは枠を作り直さない。
            cpu_frame_key = window.cpu_panel._background.cacheKey()
            panel.grab()
            self.assertEqual(panel._background.cacheKey(), frame_key)
            window.cpu_panel.grab()
            self.assertEqual(window.cpu_panel._background.cacheKey(), cpu_frame_key)
            self.assertLessEqual(render_cache.used_bytes, render_cache.max_bytes)
            window.monitor_manager.stop()
            self.assertIn("PAUSED", panel.status_view.status_label.text())
        finally:
            window.close()
        self.assertFalse(window.monitor_manager.timer.isActive())


if __name__ == "__main__":
    unittest.main()
