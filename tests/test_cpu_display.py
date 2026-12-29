"""実行: QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v"""

import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import math
import unittest
from unittest.mock import patch

from PySide6.QtCore import QSize
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from config.theme import CYAN, ORANGE, RED
from core.monitor_manager import MonitorManager
from widgets.render_cache import RenderCache, render_cache
from history.history_buffer import HistoryBuffer
from monitors.cpu_monitor import CpuMonitor
from panels.cpu_panel import CpuPanel
from widgets.meters.circular_01 import Circular01
from utils.color import COLOR_STOPS, usage_color


APP = QApplication.instance() or QApplication([])


class HistoryTests(unittest.TestCase):
    def test_time_window_instead_of_number_of_samples(self):
        history = HistoryBuffer()
        for timestamp in (0, 1, 9, 30, 60):
            history.append(timestamp, timestamp)
        self.assertEqual([s.timestamp for s in history.snapshot(60)], [0, 1, 9, 30, 60])
        self.assertEqual([s.timestamp for s in history.snapshot(61)], [1, 9, 30, 60])
        self.assertEqual(history.snapshot(121), ())

    def test_gaps_memory_limit_and_snapshot_isolation(self):
        history = HistoryBuffer(max_samples=3)
        history.append(5, 0)
        snapshot = history.snapshot(0)
        history.append(None, 1)
        history.append(float("nan"), 2)
        history.append(20, 3)
        self.assertEqual([s.value for s in history.snapshot(3)], [None, None, 20])
        self.assertEqual(snapshot[0].value, 5)
        with self.assertRaises(ValueError):
            history.append(5, 2)


class ColorTests(unittest.TestCase):
    def test_thresholds_and_continuity(self):
        for value in (0, 20, 50):
            self.assertEqual(usage_color(value).name(), CYAN.lower())
        self.assertEqual(usage_color(80).name(), ORANGE.lower())
        self.assertEqual(usage_color(100).name(), RED.lower())
        self.assertEqual(usage_color(150).name(), RED.lower())
        for value, color in COLOR_STOPS:
            self.assertEqual(usage_color(value).name(), color.lower())
            before, after = usage_color(value - .001), usage_color(value + .001)
            self.assertLessEqual(max(abs(a-b) for a, b in zip(before.getRgb(), after.getRgb())), 1)
        self.assertNotEqual(usage_color(65).name(), CYAN.lower())
        self.assertNotEqual(usage_color(65).name(), ORANGE.lower())


class CacheTests(unittest.TestCase):
    def test_high_dpi_tint_preserves_transparency(self):
        cache = RenderCache()
        mask = cache.get("hidpi", QSize(16, 16), 2,
                         lambda painter: painter.fillRect(0, 0, 8, 16, QColor("white")))
        tinted = cache.tint(mask, QColor(CYAN))
        self.assertEqual(tinted.size(), QSize(32, 32))
        self.assertEqual(tinted.devicePixelRatioF(), 2)
        self.assertEqual(tinted.toImage().pixelColor(8, 24).name(), CYAN.lower())
        self.assertEqual(tinted.toImage().pixelColor(24, 24).alpha(), 0)

    def test_reuse_lru_limit_and_mask_is_not_modified(self):
        cache = RenderCache(max_bytes=2048)
        calls = []
        def draw(painter):
            calls.append(1)
            painter.fillRect(0, 0, 16, 16, QColor("white"))
        first = cache.get("first", QSize(16, 16), 1, draw)
        self.assertEqual(first.cacheKey(), cache.get("first", QSize(16, 16), 1, draw).cacheKey())
        self.assertEqual(len(calls), 1)
        key = first.cacheKey()
        tinted = cache.tint(first, QColor("red"))
        self.assertEqual(tinted.toImage().pixelColor(8, 8).name(), "#ff0000")
        self.assertEqual(first.toImage().pixelColor(8, 8).name(), "#ffffff")
        self.assertEqual(first.cacheKey(), key)
        cache.get("second", QSize(16, 16), 1, draw)
        cache.get("third", QSize(16, 16), 1, draw)
        self.assertLessEqual(cache.used_bytes, cache.max_bytes)
        cache.get("first", QSize(16, 16), 1, draw)
        self.assertEqual(len(calls), 4)
        cache.get("large", QSize(50, 50), 1, draw)
        self.assertLessEqual(cache.used_bytes, cache.max_bytes)
        cache.clear()
        self.assertEqual(cache.used_bytes, 0)


class MonitorTests(unittest.TestCase):
    def test_load_average_in_read_and_unavailable(self):
        monitor = CpuMonitor()
        with patch.object(monitor, "_get_usage", return_value=[20, 80]), \
             patch.object(monitor, "_get_frequency", return_value=4200), \
             patch.object(monitor, "_get_temperature", return_value=None), \
             patch("monitors.cpu_monitor.psutil.getloadavg", return_value=(2.0, 1.0, .5)):
            data = monitor.read()
        self.assertEqual(data["usage"], 50)
        self.assertEqual(data["load_average"], (2, 1, .5))
        with patch("monitors.cpu_monitor.psutil.getloadavg", side_effect=OSError):
            self.assertIsNone(monitor._get_load_average())

    def test_manager_records_raw_samples_only_once_per_read(self):
        manager = MonitorManager()
        received = []
        manager.cpu_updated.connect(received.append)
        with patch.object(manager.cpu_monitor, "read", side_effect=[{"usage": 20}, {"usage": 80}]), \
             patch("core.monitor_manager.time.monotonic", side_effect=[500, 500.2, 501, 501.2]):
            manager.update_all()
            manager.update_all()
        self.assertEqual([s.value for s in manager.cpu_history.snapshot(501)], [20, 80])
        self.assertEqual(len(received[0]["usage_history"]), 1)
        self.assertEqual(len(received[1]["usage_history"]), 2)


class WidgetTests(unittest.TestCase):
    def tearDown(self):
        for window in APP.topLevelWidgets():
            window.close()
        APP.processEvents()

    def test_meter_bottom_origin_and_no_fake_missing_values(self):
        meter = Circular01()
        meter.resize(240, 240)
        meter.set_value(0)
        meter.set_temperature(48.5)
        meter.show()
        APP.processEvents()
        image = meter.grab().toImage()
        # 0%の先端は6時。背景が変化しても、底の点は明るく点灯する。
        ratio = meter.devicePixelRatioF()
        self.assertGreater(image.pixelColor(round(120 * ratio), round(208 * ratio)).green(), 150)
        self.assertEqual(meter.usage_label.text(), "0.0%")
        self.assertIn("48.5", meter.temperature_label.text())
        meter.set_value(None)
        meter.set_temperature(None)
        self.assertIn("—", meter.usage_label.text())
        self.assertIn("—", meter.temperature_label.text())
        meter.hide()
        self.assertFalse(meter._animation_timer.isActive())

    def test_panel_layout_data_routes_and_various_thread_counts(self):
        panel = CpuPanel()
        panel.resize(634, 576)
        panel.set_cpu_info({"name": "Test CPU"})
        history = HistoryBuffer()
        for timestamp in range(61):
            history.append(50 + 20 * math.sin(timestamp / 10), timestamp)
        data = {"usage": 80, "temperature": None, "frequency_mhz": 4700,
                "load_average": (2.1, 1.8, 1.4), "per_cpu": [25] * 32,
                "timestamp": 60, "usage_history": history.snapshot(60)}
        panel.update_data(data)
        panel.show()
        APP.processEvents()
        self.assertEqual(panel.main_view.frequency_label.value_label.text(), "4.70 GHz")
        self.assertEqual(panel.main_view.load_average_label.value_label.text(), "2.10 / 1.80 / 1.40")
        self.assertEqual(panel.main_view.usage_label.text(), "80.0%")
        self.assertEqual(panel.main_view.cpu_meter.value, 80)
        plot_key = panel.main_view.history_graph._plot.cacheKey()
        mask_key = panel.main_view.cpu_meter._mask.cacheKey()
        QTest.qWait(90)
        panel.grab()
        self.assertEqual(panel.main_view.history_graph._plot.cacheKey(), plot_key)
        self.assertEqual(panel.main_view.cpu_meter._mask.cacheKey(), mask_key)
        self.assertLessEqual(render_cache.used_bytes, render_cache.max_bytes)
        for count in (1, 8, 32, 64, 128, 0):
            values = [value % 101 for value in range(count)]
            panel.thread_view.update_data(values)
            APP.processEvents()
            self.assertEqual(len(panel.thread_view.bars.values), count)
            if count:
                last = panel.thread_view.bars._bar_rect(count - 1)
                self.assertLessEqual(last.bottom(), panel.thread_view.bars.height())
            values.clear()
            self.assertEqual(len(panel.thread_view.thread_usages), count)
        panel.thread_view.update_data([90] * 32)
        panel.showMinimized()
        APP.processEvents()
        QTest.qWait(70)
        self.assertFalse(panel.main_view.cpu_meter._animation_timer.isActive())
        self.assertFalse(panel.thread_view.bars._timer.isActive())
        panel.showNormal()
        APP.processEvents()
        self.assertTrue(panel.main_view.cpu_meter._animation_timer.isActive())


if __name__ == "__main__":
    unittest.main()
