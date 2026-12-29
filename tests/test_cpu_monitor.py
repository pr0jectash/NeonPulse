"""温度センサーの一時的な欠測・例外でも、全体の更新が続いて復帰することを検証。"""

import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from types import SimpleNamespace
import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from core.monitor_manager import MonitorManager
from monitors.cpu_monitor import CpuMonitor
from panels.cpu_panel import CpuPanel


APP = QApplication.instance() or QApplication([])


def temperature(value, label="Tctl"):
    return SimpleNamespace(label=label, current=value, high=None, critical=None)


class CpuTemperatureTests(unittest.TestCase):
    def test_sensor_errors_leave_other_cpu_values_available(self):
        monitor = CpuMonitor()
        errors = [TypeError("float() argument must be a string or a real number, not 'NoneType'"),
                  OSError("sensor temporarily unavailable"), ValueError("invalid sensor value"),
                  NotImplementedError(), AttributeError("sensors_temperatures")]
        for error in errors:
            with self.subTest(error=type(error).__name__), \
                 patch("monitors.cpu_monitor.psutil.sensors_temperatures", side_effect=error), \
                 patch.object(monitor, "_get_usage", return_value=[20, 80]), \
                 patch.object(monitor, "_get_frequency", return_value=4200), \
                 patch.object(monitor, "_get_load_average", return_value=(2, 1, .5)):
                data = monitor.read()
            self.assertIsNone(data["temperature"])
            self.assertEqual(data["usage"], 50)
            self.assertEqual(data["per_cpu"], [20, 80])
            self.assertEqual(data["frequency_mhz"], 4200)
            self.assertEqual(data["load_average"], (2, 1, .5))

    def test_missing_invalid_values_and_negative_real_temperatures(self):
        monitor = CpuMonitor()
        for raw in ({}, None, {"k10temp": None}, {"k10temp": []},
                    {"other_device": [temperature(50)]}):
            with self.subTest(raw=raw), patch("monitors.cpu_monitor.psutil.sensors_temperatures", return_value=raw):
                self.assertIsNone(monitor._get_temperature())
        for value in (None, float("nan"), float("inf"), float("-inf"), "not-a-number", True):
            with self.subTest(value=value), patch("monitors.cpu_monitor.psutil.sensors_temperatures",
                    return_value={"k10temp": [temperature(value), temperature(48.5, "Tdie")]}):
                self.assertEqual(monitor._get_temperature(), 48.5)
            with patch("monitors.cpu_monitor.psutil.sensors_temperatures",
                    return_value={"k10temp": [temperature(value)]}):
                self.assertIsNone(monitor._get_temperature())
        for value in (-4, 0, 52.5):
            with self.subTest(value=value), patch("monitors.cpu_monitor.psutil.sensors_temperatures",
                    return_value={"k10temp": [temperature(value)]}):
                self.assertEqual(monitor._get_temperature(), value)

    def test_manager_keeps_all_monitors_running_and_temperature_recovers(self):
        manager = MonitorManager()
        panel = CpuPanel()
        self.addCleanup(manager.close)
        self.addCleanup(panel.close)
        manager.cpu_updated.connect(panel.update_data)
        received = {key: [] for key in ("cpu", "system", "network", "storage", "process", "memory", "gpu", "chat_gpt")}
        for key, values in received.items():
            getattr(manager, f"{key}_updated").connect(values.append)
        # 添付ログと同じ失敗を2回続けた後、正常な温度が返る状況を再現する。
        responses = [TypeError("float(None)"), TypeError("float(None)"),
                     {"k10temp": [temperature(49.5)]}]
        with patch("monitors.cpu_monitor.psutil.sensors_temperatures", side_effect=responses) as read:
            manager.update_all()
            self.assertIn("—", panel.main_view.temperature_label.text())
            manager.update_all()
            self.assertIn("—", panel.main_view.temperature_label.text())
            manager.update_all()
        self.assertEqual(read.call_count, 3)
        self.assertEqual([data["temperature"] for data in received["cpu"]], [None, None, 49.5])
        self.assertIn("49.5", panel.main_view.temperature_label.text())
        for key, values in received.items():
            with self.subTest(monitor=key):
                self.assertEqual(len(values), 3)
        self.assertEqual(len(manager.cpu_history.snapshot()), 3)


if __name__ == "__main__":
    unittest.main()
