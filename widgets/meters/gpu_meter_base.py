"""GPUの2つのメーターが共有する、補間・色・キャッシュ・表示中のTimer管理。"""

import math

from PySide6.QtCore import QElapsedTimer, QEvent, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QLabel

from config.settings import ANIMATION_FPS, GPU_ROTATION_DEGREES_PER_SECOND
from config.theme import BACKGROUND_COLOR, GPU_FONT_FAMILY
from core.meter_base import MeterBase
from widgets.render_cache import render_cache
from utils.color import usage_color
from widgets.labels.usage_label import UsageLabel


class GpuMeterBase(MeterBase):
    color_changed = Signal(QColor)
    DESIGN_KEY = "gpu-meter"
    ROTATES = False

    def __init__(self):
        """2つの中央ラベルと、1つの補間Timerを用意する。子クラスが図形だけ決める。"""
        super().__init__()
        self.setMinimumSize(160, 150)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self._display_value = self._rotation = 0.0
        self._has_value = False
        self._cache_key = self._tint_key = self._label_color = None
        self.usage_label = UsageLabel(self)
        self.detail_label = QLabel("", self)
        self.detail_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.detail_label.setStyleSheet("background: transparent;")
        self._clock = QElapsedTimer()
        self._animation_timer = QTimer(self)
        self._animation_timer.setInterval(max(1, round(1000 / max(1, ANIMATION_FPS))))
        self._animation_timer.timeout.connect(self._advance_animation)

    def set_value(self, value):
        """取得値を保存して補間を開始する。欠測は0%と区別して表示する。"""
        self._has_value = value is not None and math.isfinite(value)
        super().set_value(value if self._has_value else 0)
        self._update_labels()
        self._sync_animation()

    def _rebuild_background(self):
        """サイズ・DPIに合わせた固定素材を取得し、中央にラベルを配置する。"""
        diameter = min(self.width(), self.height())
        self._x, self._y = self.width() / 2, self.height() / 2
        self._radius, self._scale = diameter * .415, diameter / 240
        ratio = self.devicePixelRatioF()
        self._mask = render_cache.get((self.DESIGN_KEY, "fixed-v1"), self.size(), ratio, self._draw_mask)
        self._rotor_mask = render_cache.get((self.DESIGN_KEY, "rotor-v1"), self.size(), ratio, self._draw_rotor) if self.ROTATES else None
        self._cache_key = (self.width(), self.height(), ratio)
        self._tint_key = None
        width = round(diameter * .43)
        left = round(self._x - width / 2)
        self.usage_label.setGeometry(left, round(self._y - diameter * .14), width, round(diameter * .22))
        self.detail_label.setGeometry(left, round(self._y + diameter * .08), width, round(diameter * .10))
        font = QFont(GPU_FONT_FAMILY)
        font.setPixelSize(max(17, round(27 * self._scale)))
        self.usage_label.setFont(font)
        font.setPixelSize(max(9, round(11 * self._scale)))
        self.detail_label.setFont(font)

    def paintEvent(self, event):
        """白いマスクを現在色に着色して保存し、固定部分と動く部分を合成する。"""
        if (self.width(), self.height(), self.devicePixelRatioF()) != self._cache_key:
            self._rebuild_background()
        color = usage_color(self._display_value)
        if color.rgba() != self._tint_key:
            self._background = render_cache.tint(self._mask, color)
            if self._rotor_mask is not None:
                self._rotor = render_cache.tint(self._rotor_mask, color)
            self._tint_key = color.rgba()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.fillRect(self.rect(), QColor(BACKGROUND_COLOR))
        painter.drawPixmap(0, 0, self._background)
        self._draw_live(painter, color)
        painter.end()

    def _update_labels(self):
        """数値と中央の補足を現在の補間色に合わせ、容量ラベルへ色を通知する。"""
        color = usage_color(self._display_value)
        self.usage_label.set_value(self._display_value if self._has_value else None, color)
        palette = self.detail_label.palette()
        if palette.color(self.detail_label.foregroundRole()) != color:
            palette.setColor(self.detail_label.foregroundRole(), color)
            self.detail_label.setPalette(palette)
        if color != self._label_color:
            self._label_color = QColor(color)
            self.color_changed.emit(color)

    def _advance_animation(self):
        """経過秒数でCPUと同じ追従式を計算する。VRAMは目標到達後にTimerを止める。"""
        if not self.isVisible() or self.window().isMinimized():
            self._animation_timer.stop()
            return
        elapsed = min(self._clock.restart() / 1000, .1)
        if self.ROTATES:
            self._rotation = (self._rotation + GPU_ROTATION_DEGREES_PER_SECOND * elapsed) % 360
        self._display_value += (self.value - self._display_value) * (1 - math.exp(-elapsed / .3))
        if abs(self.value - self._display_value) < .01:
            self._display_value = self.value
        self._update_labels()
        self.update()
        self._sync_animation()

    def _sync_animation(self):
        """非表示・最小化中は停止。GPUの外側は表示中回転、VRAMは変化中だけ更新。"""
        needed = self.ROTATES or abs(self.value - self._display_value) >= .01
        if self.isVisible() and not self.window().isMinimized() and needed:
            if not self._animation_timer.isActive():
                self._clock.start()
                self._animation_timer.start()
        else:
            self._animation_timer.stop()

    def showEvent(self, event):
        """初回・表示復帰時に最新値を反映し、親ウィンドウの状態変化も監視する。"""
        super().showEvent(event)
        self._display_value = self.value
        self._update_labels()
        self.window().installEventFilter(self)
        self._sync_animation()

    def hideEvent(self, event):
        """見えていない間は描画Timerを止める。"""
        self._animation_timer.stop()
        super().hideEvent(event)

    def eventFilter(self, watched, event):
        """親ウィンドウの最小化・復帰に合わせて停止・再開する。"""
        if watched == self.window() and event.type() == QEvent.Type.WindowStateChange:
            self._sync_animation()
        return super().eventFilter(watched, event)
