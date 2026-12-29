"""プロセスのCPU基準・RAM順・独自名・短縮表示・棒の補間と画面配線を検証する。"""

import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from types import SimpleNamespace
import unittest
from unittest.mock import patch

import psutil
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication

from config.settings import ANIMATION_FPS, PROCESS_TRANSITION_MS
from core.monitor_manager import MonitorManager
from widgets.render_cache import render_cache
from monitors.process_monitor import ProcessMonitor
from panels.main_window import MainWindow
from panels.process_panel import ProcessPanel
from panels.process.table_model import ProcessTableModel
from utils.process_name import compact_command, process_display_name
from widgets.bars.usage_bar import UsageBarDelegate


APP = QApplication.instance() or QApplication([])


class FakeProcess:
    def __init__(self, pid=10, start=1, user=100, system=30, rss=200, cmdline=None, running=True):
        self.info = {"pid": pid, "name": "python3", "create_time": start,
                     "cpu_times": SimpleNamespace(user=user, system=system),
                     "memory_info": SimpleNamespace(rss=rss), "status": psutil.STATUS_RUNNING}
        self._cmdline = cmdline or ["/usr/bin/python3", "/home/person/project/main.py"]
        self._running = running
        self.command_reads = 0

    def is_running(self):
        return self._running

    def cmdline(self):
        self.command_reads += 1
        if isinstance(self._cmdline, Exception):
            raise self._cmdline
        return self._cmdline


def row(pid=10, start=1, cpu=25, ram=10, custom=False):
    return {"pid": pid, "identity": (pid, start), "display_name": "FLASK" if custom else "python3 project/main.py",
            "command": "python3 project/main.py", "custom_name": custom,
            "cpu_percent": cpu, "ram_percent": ram, "ram_bytes": 1024**3}


class ProcessNameTests(unittest.TestCase):
    rules = (
        {"match": "*flask*", "label": "FLASK"},
        {"match": "*django*", "label": "DJANGO"},
        {"match": "*blender*", "label": "BLENDER"},
        {"match": "*postgres*", "label": "POSTGRESQL"},
    )

    def test_aliases_scripts_modules_and_executables(self):
        for command, expected in [
                (["python3", "flask"], "FLASK"),
                (["/usr/bin/python3", "-u", "/home/person/flask/src/main.py"], "FLASK"),
                (["python3", "-m", "django"], "DJANGO"),
                (["/opt/blender/blender"], "BLENDER"), (["/usr/lib/postgresql/16/bin/postgres"], "POSTGRESQL")]:
            result = process_display_name(command, rules=self.rules)
            self.assertEqual(result["display_name"], expected)
            self.assertTrue(result["custom_name"])

    def test_arguments_and_inline_code_do_not_mislabel_applications(self):
        for command in (["cat", "/tmp/flask.log"], ["python3", "worker.py", "--name", "flask"],
                        ["python3", "-c", "print('flask')"]):
            self.assertFalse(process_display_name(command, rules=self.rules)["custom_name"])
        rules = ({"match": "*worker.py", "label": "MY WORKER"},)
        self.assertEqual(process_display_name(["python3", "worker.py"], rules=rules)["display_name"], "MY WORKER")

    def test_short_commands_hide_home_session_inline_code_and_secret_options(self):
        command = ["/usr/bin/python3", "/home/exampleuser/my_project/src/main.py", "--config=/home/exampleuser/private/config.json",
                   "exampleuser@Project", "--token=secret", "--password", "secret", "--cwd", "/home/exampleuser"]
        text = compact_command(command)
        self.assertIn("python3 my_project/main.py", text)
        self.assertIn("--config=config.json", text)
        for hidden in ("exampleuser", "/home/", "@Project", "secret"):
            self.assertNotIn(hidden, text)
        self.assertIn("[session]", text)
        self.assertIn("[hidden]", text)
        self.assertEqual(compact_command(["python3", "-c", "print('secret')"]), "python3 -c [inline]")
        self.assertEqual(compact_command([], "kernel_worker"), "kernel_worker")
        self.assertEqual(compact_command(["curl", "https://example.com/path"]), "curl https://example.com/path")


class ProcessMonitorTests(unittest.TestCase):
    def make_monitor(self, timestamps):
        with patch("monitors.process_monitor.psutil.cpu_count", return_value=4):
            return ProcessMonitor(clock=iter(timestamps).__next__)

    def test_cpu_whole_pc_elapsed_and_negative_counter_rebases(self):
        monitor = self.make_monitor([0, 2, 3, 4])
        frames = [[FakeProcess(user=user, system=system)] for user, system in [(100, 30), (102, 30), (10, 30), (11, 30)]]
        with patch("monitors.process_monitor.psutil.process_iter", side_effect=frames), \
             patch("monitors.process_monitor.psutil.virtual_memory", return_value=SimpleNamespace(total=1000)):
            self.assertIsNone(monitor.read()["processes"][0]["cpu_percent"])
            self.assertEqual(monitor.read()["processes"][0]["cpu_percent"], 25)
            self.assertEqual(monitor.read()["processes"][0]["cpu_percent"], 0)
            self.assertEqual(monitor.read()["processes"][0]["cpu_percent"], 25)

    def test_ram_sort_unknown_values_and_kernel_name(self):
        monitor = self.make_monitor([0])
        small, big, protected = FakeProcess(20, rss=100), FakeProcess(10, rss=300), FakeProcess(30)
        protected.info.update(memory_info=None, cpu_times=None, create_time=None, name="kernel_worker")
        protected._cmdline = psutil.AccessDenied(30)
        with patch("monitors.process_monitor.psutil.process_iter", return_value=[small, protected, big]), \
             patch("monitors.process_monitor.psutil.virtual_memory", return_value=SimpleNamespace(total=1000)):
            rows = monitor.read()["processes"]
        self.assertEqual([entry["pid"] for entry in rows], [10, 20, 30])
        self.assertEqual(rows[0]["ram_percent"], 30)
        self.assertIsNone(rows[2]["ram_percent"])
        self.assertEqual(rows[2]["display_name"], "kernel_worker")

    def test_pid_reuse_dead_zombie_and_commands_cache(self):
        monitor = self.make_monitor([0, 1, 2, 3])
        live, reused = FakeProcess(), FakeProcess(start=2, user=500)
        zombie, gone = FakeProcess(40), FakeProcess(50, running=False)
        zombie.info["status"] = psutil.STATUS_ZOMBIE
        with patch("monitors.process_monitor.psutil.process_iter", side_effect=[
                [live, zombie, gone], [live], [reused], []]), \
             patch("monitors.process_monitor.psutil.virtual_memory", return_value=SimpleNamespace(total=1000)):
            self.assertEqual(len(monitor.read()["processes"]), 1)
            self.assertEqual(monitor.read()["processes"][0]["cpu_percent"], 0)
            self.assertEqual(live.command_reads, 1)
            self.assertIsNone(monitor.read()["processes"][0]["cpu_percent"])
            self.assertEqual(monitor.read()["processes"], [])
        self.assertEqual(monitor._commands, {})
        self.assertEqual(monitor._baselines, {})

    def test_missing_cpu_and_failed_read_recover_without_spike(self):
        monitor = self.make_monitor([0, 1, 2, 3, 4, 5])
        missing = FakeProcess(user=500)
        missing.info["cpu_times"] = None
        frames = [[FakeProcess()], [missing], [FakeProcess(user=1000)], [FakeProcess(user=1001)], OSError(), [FakeProcess(user=2000)]]
        with patch("monitors.process_monitor.psutil.process_iter", side_effect=frames), \
             patch("monitors.process_monitor.psutil.virtual_memory", return_value=SimpleNamespace(total=1000)):
            monitor.read()
            self.assertIsNone(monitor.read()["processes"][0]["cpu_percent"])
            self.assertIsNone(monitor.read()["processes"][0]["cpu_percent"])
            self.assertEqual(monitor.read()["processes"][0]["cpu_percent"], 25)
            self.assertFalse(monitor.read()["available"])
            self.assertIsNone(monitor.read()["processes"][0]["cpu_percent"])

    def test_command_cache_expiry_and_same_timestamp_preserve_cpu_baseline(self):
        monitor = self.make_monitor([0, 0, 1, 11])
        process = FakeProcess()
        with patch("monitors.process_monitor.psutil.process_iter", return_value=[process]), \
             patch("monitors.process_monitor.psutil.virtual_memory", return_value=SimpleNamespace(total=1000)):
            monitor.read()
            process.info["cpu_times"].user = 101
            self.assertIsNone(monitor.read()["processes"][0]["cpu_percent"])
            process.info["cpu_times"].user = 102
            self.assertEqual(monitor.read()["processes"][0]["cpu_percent"], 50)
            process._cmdline = ["/opt/blender/blender"]
            self.assertEqual(monitor.read()["processes"][0]["display_name"], "BLENDER")
        self.assertEqual(process.command_reads, 2)


class ProcessDisplayTests(unittest.TestCase):
    def tearDown(self):
        for window in APP.topLevelWidgets():
            window.close()
        APP.processEvents()

    def test_model_interpolation_survives_sorting_pid_reuse_and_missing_values(self):
        model = ProcessTableModel()
        model.set_snapshot([row(cpu=60)])
        model.advance(.5)
        self.assertEqual(model.index(0, 2).data(Qt.ItemDataRole.UserRole + 1), 30)
        model.set_snapshot([row(20, cpu=10), row(cpu=80)])
        self.assertEqual(model.index(1, 2).data(Qt.ItemDataRole.UserRole + 1), 30)
        model.advance(1)
        self.assertEqual(model.index(1, 2).data(Qt.ItemDataRole.UserRole + 1), 80)
        model.set_snapshot([row(start=2, cpu=None, ram=None)])
        self.assertEqual(model.index(0, 2).data(Qt.ItemDataRole.UserRole + 1), 0)
        self.assertIsNone(model.index(0, 2).data(Qt.ItemDataRole.UserRole))
        self.assertFalse(model.is_changing())

    def test_headers_shared_bars_online_safe_tooltips_cache_and_fps_stop(self):
        panel = ProcessPanel()
        panel.resize(652, 360)
        panel.update_data({"processes": [row(custom=True), row(20, cpu=None)]})
        panel.show()
        APP.processEvents()
        view = panel.main_view
        self.assertEqual([view.model.headerData(i, Qt.Orientation.Horizontal) for i in range(4)],
                         ["PROCESS NAME", "PID", "CPU %", "RAM %"])
        self.assertIsInstance(view.table.itemDelegateForColumn(2), UsageBarDelegate)
        self.assertIs(view.table.itemDelegateForColumn(2), view.table.itemDelegateForColumn(3))
        self.assertIn("● ONLINE", view.model.index(0, 0).data(Qt.ItemDataRole.UserRole))
        self.assertNotIn("/home/", view.model.index(0, 0).data(Qt.ItemDataRole.ToolTipRole))
        self.assertEqual(len(panel.findChildren(QTimer)), 1)
        self.assertEqual(view._timer.interval(), round(1000 / ANIMATION_FPS))
        view._clock = SimpleNamespace(restart=lambda: PROCESS_TRANSITION_MS, start=lambda: None)
        view._advance()
        self.assertFalse(view._timer.isActive())
        panel.grab()
        images = len(render_cache._images)
        panel.grab()
        self.assertEqual(len(render_cache._images), images)
        self.assertLessEqual(render_cache.used_bytes, render_cache.max_bytes)
        panel.update_data({"processes": [row(custom=True), row(20, cpu=None)]})
        self.assertFalse(view._timer.isActive())
        panel.update_data({"processes": [row(cpu=80)]})
        self.assertTrue(view._timer.isActive())
        panel.hide()
        self.assertFalse(view._timer.isActive())

    def test_scroll_anchor_preserved_when_ram_order_changes(self):
        panel = ProcessPanel()
        panel.resize(652, 360)
        rows = [row(pid=pid, cpu=0, ram=0) for pid in range(100)]
        panel.update_data({"processes": rows})
        panel.show()
        APP.processEvents()
        view = panel.main_view
        view.table.verticalScrollBar().setValue(20 * 46 + 5)
        top = view.table.rowAt(0)
        identity = view.model.rows[top]["identity"]
        offset = view.table.rowViewportPosition(top)
        panel.update_data({"processes": [rows[-1], *rows[:-1]]})
        APP.processEvents()
        new_top = view.table.rowAt(0)
        self.assertEqual(view.model.rows[new_top]["identity"], identity)
        self.assertEqual(view.table.rowViewportPosition(new_top), offset)
        self.assertEqual(len(panel.findChildren(QTimer)), 1)

    def test_manager_signal_routes_and_window_keeps_regions(self):
        manager = MonitorManager()
        received = []
        manager.process_updated.connect(received.append)
        data = {"processes": [row(custom=True)]}
        with patch.object(manager.cpu_monitor, "read", return_value={}), \
             patch.object(manager.process_monitor, "read", return_value=data) as read:
            manager.update_all()
            self.assertEqual(received, [data])
            self.assertEqual(read.call_count, 1)
            self.assertEqual(len(manager.findChildren(QTimer)), 1)
        window = MainWindow()
        window.show()
        APP.processEvents()
        self.assertEqual((window.width(), window.height()), (1920, 720))
        self.assertEqual((window.process_panel.width(), window.process_panel.height()), (652, 360))
        window.monitor_manager.process_updated.emit(data)
        self.assertEqual(window.process_panel.main_view.model.rows[0]["display_name"], "FLASK")
        window.close()
        self.assertFalse(window.monitor_manager.timer.isActive())


if __name__ == "__main__":
    unittest.main()
