"""教材/meters.pyの分割リングを、実際の監視画面で使うWidget。

起動: プロジェクト直下で .venv/bin/python main.py
値の流れ: CpuMainView → MeterBase.set_value() → このWidgetの描画。
図形の描き方はdrawing/circular.py（基本図形はshapes.py）、配色と更新間隔はconfig/を使う。
"""

import math

from PySide6.QtCore import QElapsedTimer, QEvent, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter

from config.settings import ANIMATION_INTERVAL_MS
from config.theme import BACKGROUND_COLOR, FONT_FAMILY
from core.meter_base import MeterBase
from widgets.render_cache import render_cache
from drawing.circular import draw_circular_gauge, draw_circular_mask
from utils.color import usage_color
from widgets.labels.usage_label import UsageLabel
from widgets.labels.temperature_label import TemperatureLabel


class Circular01(MeterBase):
    """4分割の外リングが回り、内リングと中央の数値が使用率を示すメーター。"""

    # 1秒あたりの回転角度。教材と同じ速さで、40秒かけて1周する。
    ROTATION_SPEED = 9.0

    def __init__(self):
        """固定描画の保存先と、表示値・回転を更新するタイマーを用意する。"""

        super().__init__()
        self.setMinimumSize(150, 150)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)

        # self.valueはMeterBaseが持つ取得値。表示値は別に持ち、滑らかに追従させる。
        self._display_value = self.value
        self._rotation = 0.0
        self._cache_key = None
        self._tint_key = None
        self._has_value = False
        self._temperature = None
        self.usage_label = UsageLabel(self)
        self.temperature_label = TemperatureLabel(self)

        self._clock = QElapsedTimer()
        self._animation_timer = QTimer(self)
        self._animation_timer.setInterval(ANIMATION_INTERVAL_MS)
        self._animation_timer.timeout.connect(self._advance_animation)
        # start()はshowEventで行う。作っただけの非表示Widgetは動かさない。

    def set_value(self, value):
        """共通の値設定を維持しつつ、未取得のNoneをラベルに反映する。"""
        self._has_value = value is not None and math.isfinite(value)
        super().set_value(value if self._has_value else 0.0)
        self._update_labels()

    def set_temperature(self, value):
        """温度を受け取る。取得処理はMonitor側に置き、ここでは表示だけを行う。"""
        self._temperature = value if value is not None and math.isfinite(value) else None
        self._update_labels()

    def _rebuild_background(self):
        """固定模様を白いマスクとして共通キャッシュから取得し、ラベルを配置する。"""

        diameter = min(self.width(), self.height())
        self._center_x = self.width() / 2
        self._center_y = self.height() / 2
        self._radius = diameter * 0.405
        self._scale = diameter / 280

        ratio = self.devicePixelRatioF()
        self._mask = render_cache.get(
            "circular01-mask-v2", self.size(), ratio, self._draw_background_mask
        )
        self._tint_key = None
        self._cache_key = (self.width(), self.height(), ratio)

        # ラベルはQLabelの部品として配置し、メーターの図形とは分けて管理する。
        label_width = round(diameter * .64)
        left = round(self._center_x - label_width / 2)
        self.usage_label.setGeometry(
            left, round(self._center_y - diameter * .19), label_width, round(diameter * .30)
        )
        self.temperature_label.setGeometry(
            left, round(self._center_y + diameter * .10), label_width, round(diameter * .15)
        )
        font = QFont(FONT_FAMILY)
        font.setPixelSize(max(18, round(34 * self._scale)))
        self.usage_label.setFont(font)
        font.setPixelSize(max(10, round(15 * self._scale)))
        self.temperature_label.setFont(font)
        self._update_labels()

    def _draw_background_mask(self, painter):
        """寸法をdrawingの素材へ渡す。模様の描き方はWidgetに持たせない。"""
        draw_circular_mask(painter, self._center_x, self._center_y, self._radius, self._scale)

    def paintEvent(self, event):
        """Qtから再描画時に呼ばれる。保存済み背景に、回転リング・使用率・数値を重ねる。"""

        key = (self.width(), self.height(), self.devicePixelRatioF())
        if self._cache_key != key:
            self._rebuild_background()

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = usage_color(self._display_value)
        tint_key = (self._mask.cacheKey(), color.rgba())
        if tint_key != self._tint_key:
            self._background = render_cache.tint(self._mask, color)
            self._tint_key = tint_key
        painter.fillRect(self.rect(), QColor(BACKGROUND_COLOR))
        painter.drawPixmap(0, 0, self._background)
        draw_circular_gauge(
            painter, self._center_x, self._center_y, self._radius, self._scale,
            self._rotation, self._display_value, color,
        )

        painter.end()

    def _update_labels(self):
        """リングと同じ色で使用率・温度を更新する。既存ラベルを毎回作り直さない。"""
        color = usage_color(self._display_value)
        self.usage_label.set_value(self._display_value if self._has_value else None, color)
        self.temperature_label.set_value(self._temperature, color)

    def _advance_animation(self):
        """時間に合わせて外リングを回し、取得値へ表示値を少しずつ近づける。"""

        if not self.isVisible() or self.window().isMinimized():
            self._animation_timer.stop()
            return

        # 秒単位で計算するので、描画回数に多少の差があっても速度がほぼ変わらない。
        elapsed = min(self._clock.restart() / 1000, 0.1)
        self._rotation = (self._rotation + self.ROTATION_SPEED * elapsed) % 360

        # 教材と同じ追従方法。取得値は変更せず、描画用の値だけを近づける。
        blend = 1 - math.exp(-elapsed / 0.3)
        self._display_value += (self.value - self._display_value) * blend
        if abs(self.value - self._display_value) < 0.01:
            self._display_value = self.value

        self._update_labels()
        self.update()

    def _sync_animation(self):
        """表示中だけタイマーを動かし、最小化・非表示中の更新を止める。"""

        if self.isVisible() and not self.window().isMinimized():
            if not self._animation_timer.isActive():
                self._clock.start()
                self._animation_timer.start()
        else:
            self._animation_timer.stop()

    def showEvent(self, event):
        """表示・復帰時に現在の取得値を反映し、アニメーションを開始する。"""

        super().showEvent(event)
        self._display_value = self.value
        self._update_labels()
        self._sync_animation()

    def hideEvent(self, event):
        """非表示時に停止する。最小化に伴う非表示の通知にも対応する。"""

        super().hideEvent(event)
        self._animation_timer.stop()

    def changeEvent(self, event):
        """このWidget自身を独立したウィンドウとして使う場合の最小化・復帰にも対応。"""

        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            self._sync_animation()
