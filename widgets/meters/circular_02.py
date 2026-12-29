"""Memory用の円形メーター02。数値は100%以上、ゲージの長さは100%まで表示する。

起動: プロジェクト直下で .venv/bin/python main.py
MemoryMainView → set_value() → drawing/circular_02.py の流れで描画する。
"""

import math

from PySide6.QtCore import QElapsedTimer, QEvent, QPointF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QLabel

from config.settings import ANIMATION_FPS, MEMORY_ROTATION_DEGREES_PER_SECOND
from config.theme import BACKGROUND_COLOR, MEMORY_FONT_FAMILY
from core.meter_base import MeterBase
from widgets.render_cache import render_cache
from drawing.circular_02 import draw_circular02_gauge, draw_circular02_mask, draw_circular02_rotor_mask
from utils.color import usage_color
from widgets.labels.usage_label import UsageLabel


class Circular02(MeterBase):
    # 容量ラベル等へ現在の補間色だけを通知する。Viewが内部Timerへ直接触れずに同期できる。
    color_changed = Signal(QColor)

    def __init__(self):
        """実測値・補間値・回転角と、固定描画2種類を用意する。Timerは1つだけ。"""
        super().__init__()
        self.setMinimumSize(180, 180)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self._raw_value = self._display_usage = 0.0
        self._has_value = False
        self._rotation = 0.0
        self._cache_key = self._tint_key = None
        self._label_color = None
        self.usage_label = UsageLabel(self)
        self.caption_label = QLabel("RAM + SWAP", self)
        self.caption_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.caption_label.setStyleSheet("background: transparent;")
        self._clock = QElapsedTimer()
        self._animation_timer = QTimer(self)
        self._animation_timer.setInterval(max(1, round(1000 / max(1, ANIMATION_FPS))))
        self._animation_timer.timeout.connect(self._advance_animation)

    def set_value(self, value):
        """100%を超える実測値を別に保存し、MeterBaseにはゲージ用の制限値を渡す。"""
        self._has_value = value is not None and math.isfinite(value)
        self._raw_value = max(0, value) if self._has_value else 0.0
        super().set_value(self._raw_value)
        self._update_labels()

    def _rebuild_background(self):
        """寸法・DPIに合わせて固定背景と回転部分のマスクを取得し、中央ラベルを配置。"""
        diameter = min(self.width(), self.height())
        self._center_x, self._center_y = self.width() / 2, self.height() / 2
        self._radius, self._scale = diameter * .40, diameter / 300
        ratio = self.devicePixelRatioF()
        self._mask = render_cache.get("circular02-background-v2", self.size(), ratio, self._draw_mask)
        self._rotor_mask = render_cache.get("circular02-rotor-v2", self.size(), ratio, self._draw_rotor_mask)
        self._cache_key = (self.width(), self.height(), ratio)
        self._tint_key = None
        width = round(diameter * .48)
        left = round(self._center_x - width / 2)
        self.usage_label.setGeometry(left, round(self._center_y - diameter * .14), width, round(diameter * .23))
        self.caption_label.setGeometry(left, round(self._center_y + diameter * .09), width, round(diameter * .10))
        font = QFont(MEMORY_FONT_FAMILY)
        font.setPixelSize(max(20, round(32 * self._scale)))
        self.usage_label.setFont(font)
        font.setPixelSize(max(9, round(12 * self._scale)))
        self.caption_label.setFont(font)
        self._update_labels()

    def _draw_mask(self, painter):
        """固定の円と発光をdrawingの素材へ渡す。"""
        draw_circular02_mask(painter, self._center_x, self._center_y, self._radius, self._scale)

    def _draw_rotor_mask(self, painter):
        """太い円弧・細い円弧・目盛りの外リングをdrawingの素材へ渡す。"""
        draw_circular02_rotor_mask(painter, self._center_x, self._center_y, self._radius, self._scale)

    def paintEvent(self, event):
        """保存済み画像を着色・回転し、現在の色とゲージを合成する。"""
        key = (self.width(), self.height(), self.devicePixelRatioF())
        if key != self._cache_key:
            self._rebuild_background()
        color = usage_color(self._display_usage)
        tint_key = (self._mask.cacheKey(), self._rotor_mask.cacheKey(), color.rgba())
        if tint_key != self._tint_key:
            self._background = render_cache.tint(self._mask, color)
            self._rotor = render_cache.tint(self._rotor_mask, color)
            self._tint_key = tint_key
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(BACKGROUND_COLOR))
        painter.drawPixmap(0, 0, self._background)
        painter.save()
        # 回転する画像の輪郭も補間し、斜めの角度でピクセルの段差が目立つのを防ぐ。
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.translate(self._center_x, self._center_y)
        painter.rotate(self._rotation)
        painter.drawPixmap(QPointF(-self._center_x, -self._center_y), self._rotor)
        painter.restore()
        if self._has_value:
            draw_circular02_gauge(painter, self._center_x, self._center_y, self._radius, self._scale,
                                  self._display_usage, color)
        painter.end()

    def _update_labels(self):
        """中央数値は100%を超えて表示する。色はCPUと共通で80%が橙、100%以上が赤。"""
        color = usage_color(self._display_usage)
        self.usage_label.set_value(self._display_usage if self._has_value else None, color)
        palette = self.caption_label.palette()
        role = self.caption_label.foregroundRole()
        if palette.color(role) != color:
            palette.setColor(role, color)
            self.caption_label.setPalette(palette)
        if color != self._label_color:
            self._label_color = QColor(color)
            self.color_changed.emit(color)

    def _advance_animation(self):
        """CPUと同じ追従式で数値・色を補間する。外リングの回転も同じTimerで更新。"""
        if not self.isVisible() or self.window().isMinimized():
            self._animation_timer.stop()
            return
        elapsed = min(self._clock.restart() / 1000, .1)
        self._rotation = (self._rotation + MEMORY_ROTATION_DEGREES_PER_SECOND * elapsed) % 360
        self._display_usage += (self._raw_value - self._display_usage) * (1 - math.exp(-elapsed / .3))
        if abs(self._raw_value - self._display_usage) < .01:
            self._display_usage = self._raw_value
        self._update_labels()
        self.update()

    def _sync_animation(self):
        """表示中だけ回転・補間を動かし、非表示・最小化中は停止する。"""
        if self.isVisible() and not self.window().isMinimized():
            if not self._animation_timer.isActive():
                self._clock.start()
                self._animation_timer.start()
        else:
            self._animation_timer.stop()

    def showEvent(self, event):
        """表示復帰時は最新値を反映し、親ウィンドウの最小化・復帰も監視する。"""
        super().showEvent(event)
        self._display_usage = self._raw_value
        self._update_labels()
        self.window().installEventFilter(self)
        self._sync_animation()

    def hideEvent(self, event):
        """非表示になったらTimerを止める。"""
        self._animation_timer.stop()
        super().hideEvent(event)

    def eventFilter(self, watched, event):
        """親ウィンドウの最小化・復帰に合わせて回転を停止・再開する。"""
        if watched == self.window() and event.type() == QEvent.Type.WindowStateChange:
            self._sync_animation()
        return super().eventFilter(watched, event)
