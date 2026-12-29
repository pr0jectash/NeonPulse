"""Systemの専用ラベル・Pだけの明滅・非表示時の停止を検証する。"""

import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from datetime import datetime
import unittest
from unittest.mock import Mock, patch

from PySide6.QtWidgets import QApplication, QLabel

from config import theme
from drawing.text import neon_text_paths
from panels.system_panel import SystemPanel
from widgets.labels.system.name_label import NeonNameLabel


APP = QApplication.instance() or QApplication([])


class SystemLabelTests(unittest.TestCase):
    def test_independent_labels_config_fonts_and_date_above_time(self):
        panel = SystemPanel()
        panel.resize(634, 144)
        panel.update_data({"current_time": datetime(2026, 10, 12, 21, 58, 3)})
        try:
            panel.show()
            APP.processEvents()
            view = panel.main_view
            self.assertEqual(view.title_label.text(), "NeonPulse")
            self.assertEqual(view.title_label.font().family(), "Ubuntu Sans")
            for label, family in ((view.date_label, theme.SYSTEM_DATE_FONT_FAMILY),
                                  (view.time_label, theme.SYSTEM_TIME_FONT_FAMILY),
                                  (panel.status_view.uptime_label, theme.SYSTEM_UPTIME_FONT_FAMILY),
                                  (panel.status_view.status_label, theme.SYSTEM_STATUS_FONT_FAMILY)):
                self.assertIsInstance(label, QLabel)
                self.assertEqual(label.font().family(), family)
                self.assertGreaterEqual(label.width(), label.sizeHint().width())
            self.assertGreaterEqual(view.title_label.width(), view.title_label.sizeHint().width())
            self.assertGreaterEqual(view.title_label.height(), view.title_label.sizeHint().height())
            self.assertLessEqual(view.date_label.geometry().bottom(), view.time_label.y())
            self.assertEqual(view.date_label.font().pixelSize(), 24)
            self.assertNotIn("SYSTEM MONITOR // LOCAL", [label.text() for label in panel.findChildren(QLabel)])
            panel.showMinimized()
            APP.processEvents()
            self.assertFalse(view.title_label._timer.isActive())
            panel.showNormal()
            APP.processEvents()
            self.assertTrue(view.title_label._timer.isActive())
        finally:
            panel.close()

    def test_fade_changes_only_p_and_reuses_cached_glow(self):
        with patch("widgets.labels.system.name_label.NEON_FLICKER_SEQUENCE",
                   ((1.0, 200, 5000), (0.0, 200, 1000))), \
             patch("widgets.labels.system.name_label.ANIMATION_FPS", 40), \
             patch("widgets.labels.system.name_label.NEON_FLICKER_FPS_RATIO", .25):
            label = NeonNameLabel()
            label.resize(300, 86)
            try:
                label.show()
                APP.processEvents()
                label._timer.stop()
                before = label.grab().toImage()
                keys = (label._stable_image.cacheKey(), label._p_on_image.cacheKey(), label._p_off_image.cacheKey())
                self.assertEqual(label._p_brightness, 1)
                self.assertEqual(label._frame_interval_ms, 100)  # 40fps × 25% = 10fps。
                # 時計だけ差し替え、描画速度に左右されず途中と終点を検証する。
                clock = Mock()
                label._fade_clock = clock
                label._advance_flicker()  # 待機終了→減光開始。ここではまだ明るさを変えない。
                self.assertEqual(label._p_brightness, 1)
                self.assertEqual(label._timer.interval(), 100)
                clock.elapsed.return_value = 100
                label._advance_flicker()
                label._timer.stop()
                self.assertAlmostEqual(label._p_brightness, .5)
                after = label.grab().toImage()
                self.assertNotEqual(before, after)
                changed = 0
                for y in range(before.height()):
                    for x in range(before.width()):
                        if before.pixel(x, y) != after.pixel(x, y):
                            # QImageは物理ピクセル。ラベル内の矩形は論理ピクセル。
                            self.assertTrue(label._flicker_rect.contains(
                                int(x / label.devicePixelRatioF()), int(y / label.devicePixelRatioF())))
                            changed += 1
                self.assertGreater(changed, 0)
                self.assertEqual(keys, (label._stable_image.cacheKey(), label._p_on_image.cacheKey(),
                                        label._p_off_image.cacheKey()))
                clock.elapsed.return_value = 200
                label._advance_flicker()
                self.assertEqual(label._p_brightness, 0)
                self.assertEqual(label._phase, "hold")
                self.assertEqual(label._timer.interval(), 1000)  # 暗いまま待つ間は10fpsで動かさない。
                label._advance_flicker()  # 次は増光開始。
                clock.elapsed.return_value = 100
                label._advance_flicker()
                self.assertAlmostEqual(label._p_brightness, .5)
                clock.elapsed.return_value = 200
                label._advance_flicker()
                self.assertEqual(label._p_brightness, 1)
                label.hide()
                self.assertFalse(label._timer.isActive())
                label.show()
                APP.processEvents()
                self.assertEqual(label._p_brightness, 1)
                self.assertTrue(label._timer.isActive())
            finally:
                label.close()

    def test_light_reaches_background_beyond_the_tube(self):
        label = NeonNameLabel()
        label.resize(300, 86)
        try:
            label.show()
            APP.processEvents()
            label.grab()
            _, path = neon_text_paths(label.text(), label.font(), label.rect(), label.text().find("P"))
            bounds = path.boundingRect()
            image = label._p_on_image.toImage()
            ratio = label.devicePixelRatioF()
            # 文字の輪郭から10px離れた位置にも、透明な光が届いている。
            x = round((bounds.right() + 10) * ratio)
            alphas = [image.pixelColor(x, y).alpha()
                      for y in range(round(bounds.top() * ratio), round(bounds.bottom() * ratio))]
            self.assertGreater(max(alphas), 0)
            self.assertLess(max(alphas), 100)
        finally:
            label.close()


if __name__ == "__main__":
    unittest.main()
