"""RAM/Swapの合算・100%超え・底始点・色補間・画像再利用・画面配線を検証する。"""

import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from types import SimpleNamespace
import unittest
from unittest.mock import patch

from PySide6.QtCore import QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication

from config.settings import ANIMATION_FPS, MEMORY_ROTATION_DEGREES_PER_SECOND
from config.theme import ORANGE, RED
from core.monitor_manager import MonitorManager
from widgets.render_cache import render_cache
from drawing.circular_02 import draw_circular02_gauge
from monitors.memory_monitor import MemoryMonitor
from panels.main_window import MainWindow
from panels.memory_panel import MemoryPanel
from widgets.meters.circular_01 import Circular01
from widgets.meters.circular_02 import Circular02


APP = QApplication.instance() or QApplication([])
GiB = 1024**3


def data(usage=125, swap_used=10 * GiB, swap_total=16 * GiB):
    return {"usage": usage, "ram_total_bytes": 32 * GiB, "ram_used_bytes": 30 * GiB,
            "swap_used_bytes": swap_used, "swap_total_bytes": swap_total}


class MemoryMonitorTests(unittest.TestCase):
    def test_combined_usage_above_100_uses_total_minus_available(self):
        with patch("monitors.memory_monitor.psutil.virtual_memory", return_value=SimpleNamespace(
                total=32 * GiB, available=2 * GiB, used=5 * GiB)), \
             patch("monitors.memory_monitor.psutil.swap_memory", return_value=SimpleNamespace(total=16 * GiB, used=10 * GiB)):
            result = MemoryMonitor().read()
        self.assertEqual(result["ram_used_bytes"], 30 * GiB)
        self.assertEqual(result["combined_used_bytes"], 40 * GiB)
        self.assertEqual(result["usage"], 125)
        self.assertEqual(result["swap_total_bytes"], 16 * GiB)

    def test_swap_disabled_is_zero_and_ram_usage_still_available(self):
        with patch("monitors.memory_monitor.psutil.virtual_memory", return_value=SimpleNamespace(total=100, available=20)), \
             patch("monitors.memory_monitor.psutil.swap_memory", return_value=SimpleNamespace(total=0, used=0)):
            result = MemoryMonitor().read()
        self.assertEqual(result["usage"], 80)
        self.assertEqual(result["swap_used_bytes"], 0)

    def test_missing_ram_or_swap_does_not_invent_combined_usage(self):
        with patch("monitors.memory_monitor.psutil.virtual_memory", side_effect=OSError), \
             patch("monitors.memory_monitor.psutil.swap_memory", return_value=SimpleNamespace(total=100, used=10)):
            result = MemoryMonitor().read()
        self.assertIsNone(result["usage"])
        self.assertIsNone(result["ram_total_bytes"])
        self.assertEqual(result["swap_used_bytes"], 10)
        with patch("monitors.memory_monitor.psutil.virtual_memory", return_value=SimpleNamespace(total=100, available=20)), \
             patch("monitors.memory_monitor.psutil.swap_memory", side_effect=OSError):
            result = MemoryMonitor().read()
        self.assertIsNone(result["usage"])
        self.assertIsNone(result["swap_used_bytes"])
        self.assertEqual(result["ram_used_bytes"], 80)

    def test_invalid_capacity_does_not_divide_by_zero_or_render_nan(self):
        for total, available in ((0, 0), (-1, 0), (100, float("nan"))):
            with patch("monitors.memory_monitor.psutil.virtual_memory", return_value=SimpleNamespace(total=total, available=available)), \
                 patch("monitors.memory_monitor.psutil.swap_memory", return_value=SimpleNamespace(total=0, used=0)):
                self.assertIsNone(MemoryMonitor().read()["usage"])
        with patch("monitors.memory_monitor.psutil.swap_memory", return_value=SimpleNamespace(total=0, used=10)):
            self.assertEqual(MemoryMonitor()._read_swap(), (None, None))


class MemoryDisplayTests(unittest.TestCase):
    def tearDown(self):
        for window in APP.topLevelWidgets():
            window.close()
        APP.processEvents()

    def test_bottom_origin_and_gauge_saturates_at_one_turn(self):
        painter = SimpleNamespace(save=lambda: None, restore=lambda: None)
        with patch("drawing.circular_02.draw_arc") as arc, patch("drawing.circular_02.draw_dot"):
            draw_circular02_gauge(painter, 150, 150, 120, 1, 50, QColor(ORANGE))
            self.assertEqual(arc.call_args.args[4:6], (270, -180))
            draw_circular02_gauge(painter, 150, 150, 120, 1, 125, QColor(RED))
            self.assertEqual(arc.call_args.args[4:6], (270, -360))
            arc.reset_mock()
            draw_circular02_gauge(painter, 150, 150, 120, 1, 0, QColor(RED))
            arc.assert_not_called()

    def test_125_percent_label_red_full_gauge_and_separate_design(self):
        panel = MemoryPanel()
        panel.resize(634, 360)
        panel.update_data(data())
        panel.show()
        APP.processEvents()
        view, meter = panel.main_view, panel.main_view.memory_meter
        self.assertEqual(meter.value, 100)
        self.assertEqual(meter._raw_value, 125)
        self.assertEqual(meter.usage_label.text(), "125.0%")
        self.assertEqual(meter.usage_label.palette().color(meter.usage_label.foregroundRole()), QColor(RED))
        self.assertEqual(view.total_label.value_label.text(), "32.0 GiB")
        self.assertEqual(view.swap_label.value_label.text(), "10.0 GiB")
        self.assertEqual(view.total_label.value_label.palette().color(view.total_label.value_label.foregroundRole()), QColor(RED))
        self.assertIsInstance(meter, Circular02)
        self.assertNotIsInstance(meter, Circular01)
        self.assertEqual(len(panel.findChildren(QTimer)), 1)
        self.assertEqual(meter._animation_timer.interval(), round(1000 / ANIMATION_FPS))
        self.assertFalse(panel.grab().isNull())

    def test_color_and_value_interpolate_together_to_orange_and_red(self):
        panel = MemoryPanel()
        panel.resize(634, 360)
        panel.update_data(data(80))
        panel.show()
        APP.processEvents()
        meter = panel.main_view.memory_meter
        self.assertEqual(meter.usage_label.palette().color(meter.usage_label.foregroundRole()), QColor(ORANGE))
        panel.update_data(data(125))
        self.assertEqual(meter._display_usage, 80)
        meter._clock = SimpleNamespace(restart=lambda: 100, start=lambda: None)
        previous = meter._rotation
        meter._advance_animation()
        self.assertGreater(meter._display_usage, 80)
        self.assertLess(meter._display_usage, 100)
        self.assertAlmostEqual(meter._rotation, (previous + MEMORY_ROTATION_DEGREES_PER_SECOND * .1) % 360)
        intermediate = meter.usage_label.palette().color(meter.usage_label.foregroundRole())
        self.assertNotEqual(intermediate, QColor(ORANGE))
        self.assertNotEqual(intermediate, QColor(RED))
        self.assertEqual(panel.main_view.swap_label.value_label.palette().color(
            panel.main_view.swap_label.value_label.foregroundRole()), intermediate)
        for _ in range(40):
            meter._advance_animation()
        self.assertEqual(meter.usage_label.text(), "125.0%")
        self.assertEqual(meter.usage_label.palette().color(meter.usage_label.foregroundRole()), QColor(RED))

    def test_rotation_reuses_masks_and_tinted_pixmaps_hides_and_resumes(self):
        panel = MemoryPanel()
        panel.resize(634, 360)
        panel.update_data(data(42))
        panel.show()
        APP.processEvents()
        meter = panel.main_view.memory_meter
        mask, rotor, tinted = meter._mask.cacheKey(), meter._rotor_mask.cacheKey(), meter._rotor.cacheKey()
        meter._clock = SimpleNamespace(restart=lambda: 100, start=lambda: None)
        meter._advance_animation()
        panel.grab()
        self.assertEqual(meter._mask.cacheKey(), mask)
        self.assertEqual(meter._rotor_mask.cacheKey(), rotor)
        self.assertEqual(meter._rotor.cacheKey(), tinted)
        self.assertLessEqual(render_cache.used_bytes, render_cache.max_bytes)
        panel.hide()
        self.assertFalse(meter._animation_timer.isActive())
        panel.show()
        APP.processEvents()
        self.assertTrue(meter._animation_timer.isActive())
        panel.showMinimized()
        APP.processEvents()
        self.assertFalse(meter._animation_timer.isActive())
        panel.showNormal()
        APP.processEvents()
        self.assertTrue(meter._animation_timer.isActive())

    def test_disabled_swap_missing_values_and_no_fake_gauge(self):
        panel = MemoryPanel()
        panel.update_data(data(80, 0, 0))
        self.assertEqual(panel.main_view.swap_label.value_label.text(), "0.0 GiB")
        self.assertEqual(panel.main_view.swap_label.caption_label.text(), "DISABLED")
        panel.update_data({})
        self.assertEqual(panel.main_view.total_label.value_label.text(), "—")
        self.assertEqual(panel.main_view.memory_meter.usage_label.text(), "— %")
        self.assertFalse(panel.main_view.memory_meter._has_value)
        panel.main_view.memory_meter.set_value(float("nan"))
        self.assertFalse(panel.main_view.memory_meter._has_value)

    def test_manager_routes_memory_with_one_sensor_timer_and_keeps_window_size(self):
        manager = MonitorManager()
        received = []
        manager.memory_updated.connect(received.append)
        with patch.object(manager.cpu_monitor, "read", return_value={}), \
             patch.object(manager.memory_monitor, "read", return_value=data()) as read:
            manager.update_all()
            self.assertEqual(received, [data()])
            self.assertEqual(read.call_count, 1)
            self.assertEqual(len(manager.findChildren(QTimer)), 1)
        window = MainWindow()
        window.show()
        APP.processEvents()
        self.assertEqual((window.width(), window.height()), (1920, 720))
        self.assertEqual((window.memory_panel.width(), window.memory_panel.height()), (317, 245))
        self.assertEqual((window.codex_panel.width(), window.codex_panel.height()), (317, 245))
        self.assertEqual(window.gpu_panel.height(), 475)
        # 小さいMemory領域でも、容量ラベルとメーターが領域内に収まることを確認する。
        view = window.memory_panel.main_view
        self.assertTrue(view.rect().contains(view.memory_meter.geometry()))
        for capacity in (view.total_label, view.swap_label):
            for label in (capacity.title_label, capacity.value_label, capacity.caption_label):
                self.assertTrue(capacity.rect().contains(label.geometry()))
        self.assertEqual(len(window.findChildren(Circular01)), 1)
        self.assertEqual(len(window.findChildren(Circular02)), 1)
        window.monitor_manager.memory_updated.emit(data())
        self.assertEqual(window.memory_panel.main_view.memory_meter._raw_value, 125)
        window.close()
        self.assertFalse(window.monitor_manager.timer.isActive())


if __name__ == "__main__":
    unittest.main()
