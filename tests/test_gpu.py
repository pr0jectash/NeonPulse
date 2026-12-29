"""GPU取得のABI・欠測と再接続・外リング拡大・色・履歴・低負荷描画を検証する。"""

import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from PySide6.QtCore import QRectF, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication

from config.settings import ANIMATION_FPS, GPU_OUTER_MIN_SCALE, GPU_RETRY_SECONDS
from config.theme import ORANGE, RED
from core.monitor_manager import MonitorManager
from widgets.render_cache import render_cache
from drawing.graphs_gpu import gpu_series_segments
from history.history_buffer import HistorySample
from monitors.gpu_monitor import GpuMonitor
from monitors.nvml_reader import NvmlError, NvmlReader
from panels.gpu_panel import GpuPanel
from panels.main_window import MainWindow
from widgets.labels.gpu.vram_label import VramCapacityLabel


APP = QApplication.instance() or QApplication([])
GiB = 1024**3


def snapshot(usage=80, vram_usage=80):
    return {"name": "NVIDIA GeForce RTX 4060 Ti", "available": True,
            "usage": usage, "temperature": 52, "frequency_mhz": 2535,
            "vram_total_bytes": 16 * GiB, "vram_used_bytes": 16 * GiB * vram_usage / 100,
            "vram_usage": vram_usage}


def fake_library():
    library = SimpleNamespace()
    for name in ("nvmlInit_v2", "nvmlShutdown", "nvmlDeviceGetHandleByIndex_v2", "nvmlDeviceGetName",
                 "nvmlDeviceGetUtilizationRates", "nvmlDeviceGetMemoryInfo", "nvmlDeviceGetTemperature", "nvmlDeviceGetClockInfo"):
        setattr(library, name, Mock(return_value=0))
    def handle(index, output):
        output._obj.value = 123
        return 0
    def name(device, output, length):
        output.value = b"NVIDIA TEST"
        return 0
    def utilization(device, output):
        output._obj.gpu, output._obj.memory = 80, 99
        return 0
    def memory(device, output):
        output._obj.total, output._obj.free, output._obj.used = 16 * GiB, 12 * GiB, 4 * GiB
        return 0
    def scalar(device, kind, output):
        output._obj.value = 1234
        return 0
    library.nvmlDeviceGetHandleByIndex_v2.side_effect = handle
    library.nvmlDeviceGetName.side_effect = name
    library.nvmlDeviceGetUtilizationRates.side_effect = utilization
    library.nvmlDeviceGetMemoryInfo.side_effect = memory
    library.nvmlDeviceGetTemperature.side_effect = scalar
    library.nvmlDeviceGetClockInfo.side_effect = scalar
    return library


class NvmlTests(unittest.TestCase):
    def test_native_pointer_outputs_units_cached_name_and_cleanup(self):
        library = fake_library()
        with patch("monitors.nvml_reader.ct.CDLL", return_value=library) as load:
            reader = NvmlReader(2)
            first, second = reader.read(), reader.read()
            self.assertEqual(first, second)
            self.assertEqual(first["name"], "NVIDIA TEST")
            self.assertEqual(first["usage"], 80)
            self.assertEqual(first["vram_used_bytes"], 4 * GiB)
            self.assertEqual(first["vram_total_bytes"], 16 * GiB)
            self.assertEqual(first["frequency_mhz"], 1234)
            load.assert_called_once_with("libnvidia-ml.so.1")
            self.assertEqual(library.nvmlDeviceGetHandleByIndex_v2.call_args.args[0], 2)
            library.nvmlDeviceGetName.assert_called_once()
            reader.close()
            reader.close()
            library.nvmlShutdown.assert_called_once()

    def test_unsupported_field_preserves_other_values(self):
        library = fake_library()
        library.nvmlDeviceGetTemperature.side_effect = None
        library.nvmlDeviceGetTemperature.return_value = 3
        with patch("monitors.nvml_reader.ct.CDLL", return_value=library):
            reader = NvmlReader(0)
            try:
                values = reader.read()
                self.assertIsNone(values["temperature"])
                self.assertEqual(values["usage"], 80)
                self.assertEqual(values["vram_used_bytes"], 4 * GiB)
            finally:
                reader.close()

    def test_handle_permission_failure_releases_initialized_library(self):
        library = fake_library()
        library.nvmlDeviceGetHandleByIndex_v2.side_effect = None
        library.nvmlDeviceGetHandleByIndex_v2.return_value = 4
        with patch("monitors.nvml_reader.ct.CDLL", return_value=library):
            with self.assertRaises(NvmlError):
                NvmlReader(0)
        library.nvmlShutdown.assert_called_once()


class GpuMonitorTests(unittest.TestCase):
    def test_vram_percentage_uses_capacity_and_reader_is_reused(self):
        reader = SimpleNamespace(read=Mock(return_value=snapshot()), close=Mock())
        factory = Mock(return_value=reader)
        monitor = GpuMonitor(index=2, reader_factory=factory)
        first = monitor.read()
        self.assertEqual(first["usage"], 80)
        self.assertAlmostEqual(first["vram_usage"], 80)
        monitor.read()
        factory.assert_called_once_with(2)
        monitor.close()
        monitor.close()
        reader.close.assert_called_once()

    def test_failed_initialization_uses_retry_interval_and_recovers(self):
        now = [100.0]
        reader = SimpleNamespace(read=Mock(return_value=snapshot()), close=Mock())
        factory = Mock(side_effect=[OSError("no driver"), reader])
        monitor = GpuMonitor(reader_factory=factory, clock=lambda: now[0])
        self.assertFalse(monitor.read()["available"])
        now[0] += GPU_RETRY_SECONDS - 1
        self.assertIsNone(monitor.read()["usage"])
        self.assertEqual(factory.call_count, 1)
        now[0] += 1
        self.assertTrue(monitor.read()["available"])
        self.assertEqual(factory.call_count, 2)
        monitor.close()

    def test_lost_gpu_drops_stale_values_and_closes_handle(self):
        reader = SimpleNamespace(read=Mock(side_effect=[snapshot(), NvmlError(15)]), close=Mock())
        monitor = GpuMonitor(reader_factory=lambda index: reader)
        self.assertTrue(monitor.read()["available"])
        missing = monitor.read()
        self.assertFalse(missing["available"])
        self.assertEqual(missing["name"], snapshot()["name"])
        self.assertIsNone(missing["usage"])
        self.assertIsNone(missing["vram_usage"])
        reader.close.assert_called_once()
        self.assertIsNone(monitor._reader)

    def test_invalid_values_do_not_create_zero_capacity_or_percent(self):
        raw = snapshot()
        reader = SimpleNamespace(read=lambda: raw, close=lambda: None)
        monitor = GpuMonitor(reader_factory=lambda index: reader)
        for total, used in ((0, 0), (10, 12), (10, -1), (float("nan"), 5)):
            raw.update(vram_total_bytes=total, vram_used_bytes=used, usage=float("nan"))
            result = monitor.read()
            self.assertIsNone(result["usage"])
            self.assertIsNone(result["vram_usage"])
        raw.update(temperature=-2)
        self.assertEqual(monitor.read()["temperature"], -2)
        monitor.close()


class GpuDisplayTests(unittest.TestCase):
    def tearDown(self):
        for window in APP.topLevelWidgets():
            window.close()
        APP.processEvents()

    def panel(self, usage=80, vram_usage=80):
        panel = GpuPanel()
        panel.resize(634, 475)
        panel.update_data(snapshot(usage, vram_usage))
        panel.show()
        APP.processEvents()
        return panel

    def test_layout_labels_independent_colors_and_two_meters(self):
        panel = self.panel(80, 100)
        view = panel.main_view
        self.assertEqual(view.gpu_meter.usage_label.text(), "80.0%")
        self.assertEqual(view.gpu_meter.detail_label.text(), "52 °C")
        self.assertEqual(view.clock_label.value_label.text(), "2.54 GHz")
        self.assertEqual(view.vram_total_label.value_label.text(), "16.00 GiB")
        self.assertEqual(view.vram_used_label.value_label.text(), "16.00 GiB")
        self.assertIsInstance(view.vram_total_label, VramCapacityLabel)
        self.assertIsInstance(view.vram_used_label, VramCapacityLabel)
        self.assertEqual(view.gpu_meter.usage_label.palette().color(view.gpu_meter.usage_label.foregroundRole()), QColor(ORANGE))
        self.assertEqual(view.vram_used_label.value_label.palette().color(view.vram_used_label.value_label.foregroundRole()), QColor(RED))
        self.assertEqual(len(panel.findChildren(QTimer)), 2)
        self.assertEqual(view.gpu_meter._animation_timer.interval(), round(1000 / ANIMATION_FPS))
        for widget in (view.gpu_meter, view.vram_meter, view.clock_label, view.history_graph,
                       view.vram_total_label, view.vram_used_label):
            self.assertTrue(view.rect().contains(widget.geometry()))

    def test_outer_radius_grows_smoothly_without_rebuilding_masks(self):
        panel = self.panel(0, 0)
        meter = panel.main_view.gpu_meter
        self.assertAlmostEqual(meter.outer_scale(), GPU_OUTER_MIN_SCALE)
        mask, rotor = meter._mask.cacheKey(), meter._rotor_mask.cacheKey()
        meter._clock = SimpleNamespace(restart=lambda: 100, start=lambda: None)
        panel.update_data(snapshot(100, 0))
        previous = meter._rotation
        meter._advance_animation()
        self.assertGreater(meter.outer_scale(), GPU_OUTER_MIN_SCALE)
        self.assertLess(meter.outer_scale(), 1)
        self.assertNotEqual(meter._rotation, previous)
        for _ in range(40):
            meter._advance_animation()
        panel.grab()
        self.assertEqual(meter.outer_scale(), 1)
        self.assertEqual(meter.usage_label.text(), "100.0%")
        self.assertEqual(meter._mask.cacheKey(), mask)
        self.assertEqual(meter._rotor_mask.cacheKey(), rotor)
        self.assertLessEqual(render_cache.used_bytes, render_cache.max_bytes)

    def test_vram_stops_when_settled_and_gpu_stops_when_hidden_or_minimized(self):
        panel = self.panel()
        gpu, vram = panel.main_view.gpu_meter, panel.main_view.vram_meter
        self.assertTrue(gpu._animation_timer.isActive())
        self.assertFalse(vram._animation_timer.isActive())
        panel.update_data(snapshot(80, 30))
        self.assertTrue(vram._animation_timer.isActive())
        vram._clock = SimpleNamespace(restart=lambda: 100, start=lambda: None)
        for _ in range(40):
            vram._advance_animation()
        self.assertFalse(vram._animation_timer.isActive())
        panel.showMinimized()
        APP.processEvents()
        self.assertFalse(gpu._animation_timer.isActive())
        panel.showNormal()
        APP.processEvents()
        self.assertTrue(gpu._animation_timer.isActive())
        panel.hide()
        self.assertFalse(gpu._animation_timer.isActive())

    def test_missing_values_and_long_name_keep_layout(self):
        panel = self.panel()
        panel.update_data({"name": "LONG GPU NAME " * 30, "available": False})
        view = panel.main_view
        self.assertEqual(view.gpu_meter.usage_label.text(), "— %")
        self.assertEqual(view.vram_meter.usage_label.text(), "— %")
        self.assertEqual(view.clock_label.value_label.text(), "—")
        self.assertEqual(view.vram_used_label.value_label.text(), "—")
        self.assertEqual(panel.width(), 634)
        self.assertIn("UNAVAILABLE", view.name_label.toolTip())

    def test_history_gaps_scale_and_cached_image_no_timer(self):
        area = QRectF(0, 0, 600, 100)
        samples = [(-1, 25), (0, 10), (10, 80), (20, None), (30, 150), (40, float("nan")), (60, 50)]
        segments = gpu_series_segments(area, samples, 60, 60)
        self.assertEqual([len(segment) for segment in segments], [2, 1, 1])
        self.assertEqual(segments[0][0][0].x(), 0)
        self.assertEqual(segments[1][0][0].y(), 0)
        self.assertEqual(segments[-1][0][0].x(), 600)
        panel = self.panel()
        graph = panel.main_view.history_graph
        graph.set_history(tuple(HistorySample(t, value) for t, value in samples), 60)
        graph.grab()
        grid, plot = graph._grid.cacheKey(), graph._plot.cacheKey()
        graph.grab()
        self.assertEqual(graph._grid.cacheKey(), grid)
        self.assertEqual(graph._plot.cacheKey(), plot)
        self.assertEqual(graph.findChildren(QTimer), [])

    def test_manager_routes_raw_history_once_and_window_releases_nvml(self):
        manager = MonitorManager()
        received = []
        manager.gpu_updated.connect(received.append)
        with patch.object(manager.gpu_monitor, "read", side_effect=[snapshot(20), snapshot(80)]):
            manager.update_all()
            manager.update_all()
        self.assertEqual([sample.value for sample in received[-1]["usage_history"]], [20, 80])
        self.assertEqual(len(manager.findChildren(QTimer)), 1)
        manager.close()
        window = MainWindow()
        window.show()
        APP.processEvents()
        self.assertIsInstance(window.gpu_panel, GpuPanel)
        self.assertEqual((window.gpu_panel.width(), window.gpu_panel.height()), (634, 475))
        window.monitor_manager.gpu_updated.emit(snapshot(80, 25))
        self.assertEqual(window.gpu_panel.main_view.gpu_meter.value, 80)
        self.assertEqual(window.gpu_panel.main_view.vram_meter.value, 25)
        with patch.object(window.monitor_manager.gpu_monitor, "close") as close:
            window.close()
            close.assert_called_once()
        self.assertFalse(window.monitor_manager.timer.isActive())


if __name__ == "__main__":
    unittest.main()
