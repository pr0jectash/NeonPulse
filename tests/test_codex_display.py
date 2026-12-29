"""Codex残量・失敗表示・復帰・半幅レイアウト・描画キャッシュを検証する。"""

import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from datetime import datetime
from types import SimpleNamespace
import unittest
from zoneinfo import ZoneInfo

from PySide6.QtCore import QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication, QLabel

from config.settings import ANIMATION_FPS, CHAT_GPT_BAR_TRANSITION_MS
from config.theme import ORANGE, RED
from panels.codex_panel import CodexPanel
from panels.main_window import MainWindow


APP = QApplication.instance() or QApplication([])
ZONE = ZoneInfo("Asia/Tokyo")


def snapshot(failures=0, *, status=None):
    """同じ正常値を保持したまま、通信失敗の回数だけ変更できるデータを作る。"""
    return {"status": status or ("TIMEOUT" if failures else "ONLINE"), "available": not failures,
            "consecutive_failures": failures, "failure_threshold": 3, "maintenance_required": failures >= 3,
            "updated_at": datetime(2026, 10, 15, 8, 0, tzinfo=ZONE).timestamp(),
            "five_hour": {"remaining_percent": 90, "resets_at": datetime(2026, 10, 15, 9, 30, tzinfo=ZONE).timestamp()},
            "weekly": {"remaining_percent": 98, "resets_at": datetime(2026, 10, 21, 10, 45, tzinfo=ZONE).timestamp()}}


class CodexDisplayTests(unittest.TestCase):
    def tearDown(self):
        for window in APP.topLevelWidgets():
            window.close()
        APP.processEvents()

    def panel(self, data=None):
        """実際の半幅サイズでパネルを表示し、ラベルと描画を評価できるようにする。"""
        panel = CodexPanel()
        panel.resize(317, 245)
        panel.update_data(snapshot() if data is None else data)
        panel.show()
        APP.processEvents()
        return panel

    def test_remaining_and_reset_times_fit_the_panel_and_use_distinct_colors(self):
        panel = self.panel()
        view = panel.main_view
        self.assertEqual(view.five_hour.value_label.text(), "90% LEFT")
        self.assertEqual(view.weekly.value_label.text(), "98% LEFT")
        self.assertEqual(view.five_hour.reset_label.text(), "RESET 09:30 JST")
        self.assertEqual(view.weekly.reset_label.text(), "RESET 10/21 10:45 JST")
        self.assertEqual(view.sync_label.text(), "LAST SYNC 08:00 JST")
        self.assertNotEqual(view.five_hour.bar.foreground_color(), view.weekly.bar.foreground_color())
        for label in view.findChildren(QLabel):
            with self.subTest(label=label.text()):
                self.assertGreaterEqual(label.width(), label.fontMetrics().horizontalAdvance(label.text()))
        self.assertTrue(view.rect().contains(view.footer.geometry()))
        self.assertFalse(panel.grab().isNull())
        self.assertTrue(all(not timer.isActive() for timer in panel.findChildren(QTimer)))

    def test_three_failures_preserve_geometry_and_values_then_recover(self):
        panel = self.panel()
        view = panel.main_view
        geometry = (view.five_hour.geometry(), view.weekly.geometry(), view.footer.geometry(), panel.size())
        for count in (1, 2, 3, 4):
            panel.update_data(snapshot(count))
            APP.processEvents()
            self.assertEqual(view.five_hour.value_label.text(), "90% LEFT")
            self.assertEqual(view.weekly.value_label.text(), "98% LEFT")
            self.assertEqual((view.five_hour.geometry(), view.weekly.geometry(), view.footer.geometry(), panel.size()), geometry)
            self.assertLess(view.five_hour.bar.foreground_color().alpha(), 255)
            if count < 3:
                self.assertIn("RETRY", view.notice_label.text())
                self.assertNotIn("MAINTENANCE", view.detail_label.text())
            else:
                self.assertEqual(view.notice_label.text(), "CAUTION // FETCH ERROR")
                self.assertEqual(view.detail_label.text(), "MAINTENANCE REQUIRED")
        panel.update_data(snapshot())
        self.assertEqual(view.status_label.text(), "● ONLINE")
        self.assertEqual(view.notice_label.text(), "ACCOUNT SYNCED")
        self.assertEqual(view.five_hour.bar.foreground_color().alpha(), 255)

    def test_first_async_result_has_reserved_numeric_width_without_waiting_for_layout(self):
        panel = self.panel({"status": "NOT_FETCHED"})
        data = snapshot()
        data["five_hour"]["remaining_percent"] = 100
        data["weekly"]["remaining_percent"] = 100
        panel.update_data(data)
        # Workerの通知直後、次のレイアウト処理を待たずに描画しても文字が収まる。
        for quota in (panel.main_view.five_hour, panel.main_view.weekly):
            self.assertGreaterEqual(quota.value_label.width(), quota.value_label.fontMetrics().horizontalAdvance("100% LEFT"))
        self.assertFalse(panel.grab().isNull())

    def test_missing_data_first_failures_stale_and_disabled_are_not_fake_zeroes(self):
        panel = self.panel({"status": "NOT_FETCHED"})
        view = panel.main_view
        self.assertEqual(view.five_hour.value_label.text(), "—")
        self.assertIsNone(view.five_hour.bar.value)
        self.assertEqual(view.five_hour.reset_label.text(), "RESET —")
        panel.update_data({"status": "AUTH_REQUIRED", "consecutive_failures": 3, "failure_threshold": 3})
        self.assertEqual(view.detail_label.text(), "MAINTENANCE REQUIRED")
        self.assertIsNone(view.weekly.bar.value)
        panel.update_data({"status": "DISABLED"})
        self.assertEqual(view.notice_label.text(), "MONITOR DISABLED")
        old = snapshot(status="STALE")
        old["stale"] = True
        panel.update_data(old)
        self.assertEqual(view.notice_label.text(), "SYNC DELAYED")
        self.assertEqual(view.five_hour.value_label.text(), "90% LEFT")
        missing = snapshot()
        missing["weekly"] = None
        missing["five_hour"]["resets_at"] = 2**63 - 1
        panel.update_data(missing)
        self.assertEqual(view.weekly.value_label.text(), "—")
        self.assertEqual(view.five_hour.reset_label.text(), "RESET —")
        self.assertEqual(view.detail_label.text(), "SOME LIMIT DATA UNAVAILABLE")

    def test_bar_uses_fps_only_during_changes_and_reuses_track(self):
        panel = self.panel()
        bar = panel.main_view.five_hour.bar
        panel.grab()
        track_key = bar._track.cacheKey()
        bar.set_value(40)
        self.assertTrue(bar._timer.isActive())
        self.assertEqual(bar._timer.interval(), round(1000 / ANIMATION_FPS))
        bar._clock = SimpleNamespace(elapsed=lambda: CHAT_GPT_BAR_TRANSITION_MS / 2)
        bar._advance()
        self.assertEqual(bar._display, 65)
        panel.grab()
        self.assertEqual(bar._track.cacheKey(), track_key)
        bar._clock = SimpleNamespace(elapsed=lambda: CHAT_GPT_BAR_TRANSITION_MS)
        bar._advance()
        self.assertEqual(bar._display, 40)
        self.assertFalse(bar._timer.isActive())
        # hide/showも扱うため、次の補間に使う本物の時計へ戻す。
        from PySide6.QtCore import QElapsedTimer
        bar._clock = QElapsedTimer()
        bar.set_value(20)
        self.assertEqual(bar.foreground_color(), QColor(ORANGE))
        panel.hide()
        self.assertFalse(bar._timer.isActive())
        panel.show()
        APP.processEvents()
        self.assertEqual(bar._display, 20)
        bar.set_value(5)
        self.assertEqual(bar.foreground_color(), QColor(RED))
        panel.showMinimized()
        APP.processEvents()
        self.assertFalse(bar._timer.isActive())

    def test_main_window_splits_upper_row_and_routes_codex_data(self):
        window = MainWindow()
        window.show()
        APP.processEvents()
        self.assertEqual(window.size().toTuple(), (1920, 720))
        self.assertEqual(window.memory_panel.size().toTuple(), (317, 245))
        self.assertEqual(window.codex_panel.size().toTuple(), (317, 245))
        self.assertEqual(window.gpu_panel.size().toTuple(), (634, 475))
        self.assertEqual(window.memory_panel.geometry().right() + 1, window.codex_panel.x())
        window.monitor_manager.chat_gpt_updated.emit(snapshot())
        self.assertEqual(window.codex_panel.main_view.five_hour.value_label.text(), "90% LEFT")
        for capacity in (window.memory_panel.main_view.total_label, window.memory_panel.main_view.swap_label):
            for label in capacity.findChildren(QLabel):
                self.assertGreaterEqual(label.width(), label.fontMetrics().horizontalAdvance(label.text()))


if __name__ == "__main__":
    unittest.main()
