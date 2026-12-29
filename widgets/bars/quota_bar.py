"""Codex専用の残量バー。値が変わった間だけ設定FPSで補間する。"""

import math

from PySide6.QtCore import QElapsedTimer, QEvent, QRectF, QTimer
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget

from config.settings import ANIMATION_FPS, CHAT_GPT_BAR_TRANSITION_MS
from config.theme import ORANGE, RED
from widgets.render_cache import render_cache
from drawing.quota_bar import draw_quota_fill, draw_quota_track


class QuotaBar(QWidget):
    def __init__(self, accent, parent=None):
        """実測残量と表示残量を分け、固定セルをキャッシュする。"""
        super().__init__(parent)
        self.setMinimumSize(80, 16)
        self._accent = QColor(accent)
        self._target = self._display = None
        self._muted = False
        self._clock = QElapsedTimer()
        self._timer = QTimer(self)
        self._timer.setInterval(max(1, round(1000 / max(1, ANIMATION_FPS))))
        self._timer.timeout.connect(self._advance)
        self._track_key = None

    @property
    def value(self):
        """表示先へ渡す実測残量。補間中の描画値とは分けて公開する。"""
        return self._target

    def foreground_color(self):
        """残量が少ないときは注意色へ変える。古い値は同じ色のまま薄く表示する。"""
        color = QColor(RED if self._target is not None and self._target <= 5 else
                       ORANGE if self._target is not None and self._target <= 20 else self._accent)
        if self._muted:
            color.setAlpha(130)
        return color

    def set_value(self, value, *, muted=False):
        """同じ値では再描画せず、表示中の変更だけ補間する。欠測は空のトラックにする。"""
        valid = not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)
        target = max(0, min(100, value)) if valid else None
        if target == self._target and muted == self._muted:
            return
        previous = self._display
        self._target, self._muted = target, muted
        if previous is None or target is None or not self.isVisible() or self.window().isMinimized():
            self._display = target
            self._timer.stop()
        elif target != self._display:
            self._start_value = previous
            self._clock.start()
            self._timer.start()
        self.update()

    def _advance(self):
        """設定時間内に滑らかに追従し、到達・非表示・最小化でTimerを止める。"""
        if not self.isVisible() or self.window().isMinimized() or self._target is None:
            self._timer.stop()
            return
        progress = min(1, self._clock.elapsed() / max(1, CHAT_GPT_BAR_TRANSITION_MS))
        eased = progress * progress * (3 - 2 * progress)
        self._display = self._start_value + (self._target - self._start_value) * eased
        if progress >= 1:
            self._display = self._target
            self._timer.stop()
        self.update()

    def paintEvent(self, event):
        """固定の暗いセルを再利用し、表示中の残量だけ重ねる。"""
        ratio = self.devicePixelRatioF()
        key = (self.width(), self.height(), ratio)
        if key != self._track_key:
            self._track = render_cache.get(("codex-quota-bar-v1", self._accent.rgba()), self.size(), ratio,
                lambda painter: draw_quota_track(painter, QRectF(self.rect()), self._accent))
            self._track_key = key
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self._track)
        draw_quota_fill(painter, QRectF(self.rect()), self._display, self.foreground_color())

    def showEvent(self, event):
        """表示復帰時は最新値に合わせ、親ウィンドウの最小化も監視する。"""
        super().showEvent(event)
        self._display = self._target
        self._timer.stop()
        self.window().installEventFilter(self)

    def hideEvent(self, event):
        """非表示のバーの補間を止める。"""
        self._timer.stop()
        super().hideEvent(event)

    def eventFilter(self, watched, event):
        """最小化中は描画せず、戻った時点で最新の残量へ合わせる。"""
        if watched == self.window() and event.type() == QEvent.Type.WindowStateChange:
            self._timer.stop()
            self._display = self._target
            self.update()
        return super().eventFilter(watched, event)
