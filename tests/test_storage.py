"""容量の二重計上・I/Oリセット・色補間・発光・共通Timerと画面配線を検証する。"""

import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication

from config.settings import ANIMATION_FPS, STORAGE_TRANSITION_MS
from config.theme import BACKGROUND_COLOR, STORAGE_BOTH_COLOR, STORAGE_READ_COLOR, STORAGE_WRITE_COLOR
from core.monitor_manager import MonitorManager
from widgets.render_cache import render_cache
from drawing.storage import draw_storage_fill, storage_path
from monitors.storage_monitor import StorageMonitor
from panels.main_window import MainWindow
from panels.storage_panel import StoragePanel
from widgets.storage.drive_gauge import StorageGeometry


APP = QApplication.instance() or QApplication([])


def block(name, kind="disk", major="8:0", mounts=(), children=(), rota=False, tran="sata"):
    return {"kname": name, "type": kind, "maj:min": major, "mountpoints": mounts,
            "children": children, "rota": rota, "tran": tran, "model": name + " model"}


def device(name="sda", kind="SSD"):
    return {"name": name, "kind": kind, "identity": (name, "8:0", "test"),
            "model": "test", "filesystems": {"8:1": ("/data",)}, "shared_capacity": False}


def row(name="sda", kind="SSD", usage=60, read=0, write=0):
    return {"name": name, "kind": kind, "model": "test", "usage": usage,
            "used_bytes": 60 * 1024**3 if usage is not None else None,
            "total_bytes": 100 * 1024**3 if usage is not None else None,
            "read_bps": read, "write_bps": write}


class StorageMonitorTests(unittest.TestCase):
    def test_discovery_classification_and_bind_mounts_count_once(self):
        tree = {"blockdevices": [
            block("loop0", kind="loop"),
            block("sda", children=[block("sda1", "part", "8:1", ("/data", "/bind"))]),
            block("sdb", major="8:16", rota=True),
            block("nvme0n1", major="259:0", tran="nvme")]}
        monitor = StorageMonitor()
        with patch("monitors.storage_monitor.subprocess.run", return_value=SimpleNamespace(stdout=json.dumps(tree))):
            devices = monitor._discover()
        self.assertEqual([item["kind"] for item in devices], ["M.2", "SSD", "HDD"])
        with patch("monitors.storage_monitor.psutil.disk_usage", return_value=SimpleNamespace(used=40, total=100)) as usage:
            self.assertEqual(monitor._capacity(devices[1]), (40, 100, 40))
            self.assertEqual(usage.call_count, 1)
        with patch("monitors.storage_monitor.STORAGE_KIND_OVERRIDES", {"sda": "M.2"}), \
             patch("monitors.storage_monitor.subprocess.run", return_value=SimpleNamespace(stdout=json.dumps(tree))):
            self.assertEqual(next(item for item in monitor._discover() if item["name"] == "sda")["kind"], "M.2")

    def test_capacity_is_weighted_and_partial_failure_is_unknown(self):
        monitor = StorageMonitor()
        item = device()
        item["filesystems"]["8:2"] = ("/home",)
        with patch("monitors.storage_monitor.psutil.disk_usage", side_effect=[
                SimpleNamespace(used=90, total=100), SimpleNamespace(used=10, total=900)]):
            self.assertEqual(monitor._capacity(item), (100, 1000, 10))
        with patch("monitors.storage_monitor.psutil.disk_usage", side_effect=OSError):
            self.assertEqual(monitor._capacity(item), (None, None, None))
        item["filesystems"] = {}
        self.assertEqual(monitor._capacity(item), (None, None, None))

    def test_shared_volume_capacity_is_not_assigned_to_each_physical_disk(self):
        volume = block("dm-0", "lvm", "253:0", ("/data",))
        tree = {"blockdevices": [block("sda", children=[volume]), block("sdb", major="8:16", children=[volume])]}
        monitor = StorageMonitor()
        with patch("monitors.storage_monitor.subprocess.run", return_value=SimpleNamespace(stdout=json.dumps(tree))):
            devices = monitor._discover()
        self.assertTrue(all(item["shared_capacity"] for item in devices))
        self.assertEqual(monitor._capacity(devices[0]), (None, None, None))

    def test_elapsed_seconds_drop_rebase_and_partition_io_excluded(self):
        monitor = StorageMonitor(clock=iter([0, 2, 3, 4]).__next__)
        frames = [{"sda": SimpleNamespace(read_bytes=r, write_bytes=w),
                   "sda1": SimpleNamespace(read_bytes=999999, write_bytes=999999)}
                  for r, w in [(1000, 1000), (1200, 1500), (200, 1600), (250, 1700)]]
        with patch.object(monitor, "_discover", return_value=[device()]) as discover, \
             patch.object(monitor, "_capacity", return_value=(40, 100, 40)), \
             patch("monitors.storage_monitor.psutil.disk_io_counters", side_effect=frames) as read:
            self.assertIsNone(monitor.read()["read_bps"])
            data = monitor.read()
            self.assertEqual((data["read_bps"], data["write_bps"]), (100, 250))
            self.assertEqual(data["devices"][0]["usage"], 40)
            self.assertEqual(monitor.read()["read_bps"], 0)
            self.assertEqual(monitor.read()["read_bps"], 50)
            read.assert_called_with(perdisk=True, nowrap=False)
            self.assertEqual(discover.call_count, 1)

    def test_missing_io_recovery_and_same_timestamp_do_not_spike(self):
        monitor = StorageMonitor(clock=iter([0, 0, 1, 2, 3, 4]).__next__)
        frames = [{"sda": SimpleNamespace(read_bytes=value, write_bytes=value)} for value in [100, 200, 400]]
        frames += [OSError(), {"sda": SimpleNamespace(read_bytes=10000, write_bytes=10000)},
                   {"sda": SimpleNamespace(read_bytes=10050, write_bytes=10050)}]
        with patch.object(monitor, "_discover", return_value=[device()]), \
             patch.object(monitor, "_capacity", return_value=(40, 100, 40)), \
             patch("monitors.storage_monitor.psutil.disk_io_counters", side_effect=frames):
            self.assertIsNone(monitor.read()["read_bps"])
            self.assertIsNone(monitor.read()["read_bps"])
            self.assertEqual(monitor.read()["read_bps"], 300)
            self.assertIsNone(monitor.read()["read_bps"])
            self.assertIsNone(monitor.read()["read_bps"])
            self.assertEqual(monitor.read()["read_bps"], 50)

    def test_discovery_failure_and_refresh_do_not_crash(self):
        monitor = StorageMonitor(clock=iter([0, 1, 31]).__next__)
        with patch.object(monitor, "_discover", side_effect=[OSError(), [device()]]) as discover, \
             patch.object(monitor, "_capacity", return_value=(None, None, None)), \
             patch("monitors.storage_monitor.psutil.disk_io_counters", return_value={}):
            self.assertEqual(monitor.read()["devices"], [])
            self.assertEqual(monitor.read()["devices"], [])
            self.assertEqual(len(monitor.read()["devices"]), 1)
            self.assertEqual(discover.call_count, 2)


class StorageDisplayTests(unittest.TestCase):
    def tearDown(self):
        for window in APP.topLevelWidgets():
            window.close()
        APP.processEvents()

    def test_three_distinct_shapes_fill_from_bottom_and_clip(self):
        area = QRectF(20, 10, 60, 110)
        self.assertNotEqual(storage_path("M.2", area), storage_path("SSD", area))
        self.assertNotEqual(storage_path("SSD", area), storage_path("HDD", area))
        for kind in ("M.2", "SSD", "HDD"):
            image = QImage(100, 140, QImage.Format.Format_ARGB32_Premultiplied)
            image.fill(Qt.GlobalColor.transparent)
            painter = QPainter(image)
            draw_storage_fill(painter, kind, area, 50, STORAGE_READ_COLOR)
            painter.end()
            self.assertEqual(image.pixelColor(50, 40).alpha(), 0)
            self.assertGreater(image.pixelColor(50, 100).alpha(), 0)
            self.assertEqual(image.pixelColor(5, 100).alpha(), 0)

    def test_read_write_both_and_midpoint_colors_retarget_without_jump(self):
        gauge = StorageGeometry("SSD")
        initial = QColor(gauge._color)
        gauge.set_values(50, 1, 0)
        self.assertEqual(gauge._color, initial)
        gauge.advance(.5)
        midpoint = QColor(gauge._color)
        self.assertNotEqual(midpoint, initial)
        self.assertNotEqual(midpoint, QColor(STORAGE_READ_COLOR))
        self.assertEqual(gauge._level, 25)
        gauge.set_values(50, 0, 1)
        self.assertEqual(gauge._color, midpoint)
        gauge.advance(1)
        self.assertEqual(gauge._color, QColor(STORAGE_WRITE_COLOR))
        gauge.set_values(50, 1, 1)
        gauge.advance(1)
        self.assertEqual(gauge._color, QColor(STORAGE_BOTH_COLOR))

    def test_panel_shared_fps_timer_cache_background_and_static_stop(self):
        panel = StoragePanel()
        panel.resize(326, 360)
        panel.update_data({"devices": [row("nvme0n1", "M.2", read=1), row(write=1),
                                       row("sdb", "HDD", read=1, write=1)],
                           "read_bps": 1024, "write_bps": 2048})
        panel.show()
        APP.processEvents()
        view = panel.devices_view
        self.assertEqual(len(panel.findChildren(QTimer)), 1)
        self.assertEqual(view._timer.interval(), round(1000 / ANIMATION_FPS))
        self.assertTrue(view._timer.isActive())
        view._clock = SimpleNamespace(restart=lambda: STORAGE_TRANSITION_MS, start=lambda: None)
        view._advance()
        self.assertFalse(view._timer.isActive())
        self.assertEqual(panel.main_view.read_label.value_label.text(), "1.0 KiB/s")
        self.assertEqual(panel.main_view.write_label.value_label.text(), "2.0 KiB/s")
        image = panel.grab().toImage()
        background = view.content.palette().color(view.content.backgroundRole())
        self.assertEqual(background, QColor(BACKGROUND_COLOR))
        geometry = view.gauges["sda"].geometry_widget
        mask_key, glow_key = geometry._mask.cacheKey(), geometry._glow.cacheKey()
        panel.grab()
        self.assertEqual(geometry._mask.cacheKey(), mask_key)
        self.assertEqual(geometry._glow.cacheKey(), glow_key)
        self.assertLessEqual(render_cache.used_bytes, render_cache.max_bytes)
        self.assertFalse(image.isNull())
        panel.update_data({"devices": [row("nvme0n1", "M.2", read=1), row(write=1),
                                       row("sdb", "HDD", read=1, write=1)]})
        self.assertFalse(view._timer.isActive())
        panel.update_data({"devices": [row("nvme0n1", "M.2", read=0)]})
        self.assertTrue(view._timer.isActive())
        panel.hide()
        self.assertFalse(view._timer.isActive())

    def test_multiple_devices_and_missing_types_stay_separate(self):
        panel = StoragePanel()
        panel.update_data({"devices": [row("sda"), row("sdc", usage=None)]})
        self.assertEqual(set(panel.devices_view.gauges), {"sda", "sdc", "empty-M.2", "empty-HDD"})
        self.assertEqual(panel.devices_view.gauges["sdc"].usage_label.text(), "—")
        self.assertEqual(panel.devices_view.gauges["sdc"].capacity_label.text(), "UNAVAILABLE")

    def test_manager_and_main_window_route_storage_without_sensor_timer(self):
        manager = MonitorManager()
        received = []
        manager.storage_updated.connect(received.append)
        data = {"devices": [row()], "read_bps": 1024, "write_bps": 2048}
        with patch.object(manager.cpu_monitor, "read", return_value={}), \
             patch.object(manager.storage_monitor, "read", return_value=data) as read:
            manager.update_all()
            self.assertEqual(received, [data])
            self.assertEqual(read.call_count, 1)
            self.assertEqual(len(manager.findChildren(QTimer)), 1)
        window = MainWindow()
        window.show()
        APP.processEvents()
        self.assertEqual((window.width(), window.height()), (1920, 720))
        self.assertEqual((window.storage_panel.width(), window.storage_panel.height()), (326, 360))
        window.monitor_manager.storage_updated.emit(data)
        self.assertEqual(window.storage_panel.main_view.write_label.value_label.text(), "2.0 KiB/s")
        window.close()
        self.assertFalse(window.monitor_manager.timer.isActive())


if __name__ == "__main__":
    unittest.main()
