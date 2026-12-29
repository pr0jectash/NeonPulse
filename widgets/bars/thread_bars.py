"""複数の使用率を1つのWidgetで描く横棒。スレッドごとのタイマーは作らない。"""

import math

from PySide6.QtCore import QElapsedTimer, QEvent, Qt, QTimer
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QWidget

from config.settings import ANIMATION_INTERVAL_MS
from widgets.render_cache import render_cache
from drawing.bars import bar_rect, draw_bar_placeholder, draw_bar_tracks, draw_bar_values
from utils.color import usage_color


class ThreadBars(QWidget):
    ROW_HEIGHT = 22

    def __init__(self, parent=None):
        """全スレッドの値と、補間用のタイマーを1つだけ準備する。"""
        super().__init__(parent)
        self.values = []
        self._display_values = []
        self._columns = 1
        self._rows = 0
        self._cache_key = None
        self._clock = QElapsedTimer()
        self._timer = QTimer(self)
        self._timer.setInterval(ANIMATION_INTERVAL_MS)
        self._timer.timeout.connect(self._advance)

    def set_values(self, values):
        """取得された個数に合わせて値を保持する。論理CPU数を32などに固定しない。"""
        values = [max(0, min(100, value)) if math.isfinite(value) else 0 for value in values]
        if len(values) != len(self.values):
            self._display_values = values.copy()
            self._cache_key = None
        self.values = values
        self._update_layout()
        self._sync_animation()
        self.update()

    def _update_layout(self):
        """通常は画像どおり3列。狭い場合は列を減らし、多い場合は縦にスクロールする。"""
        columns = min(3, max(1, self.width() // 130), max(1, len(self.values)))
        rows = math.ceil(len(self.values) / columns)
        if (columns, rows) != (self._columns, self._rows):
            self._columns, self._rows = columns, rows
            self._cache_key = None
        height = max(24, rows * self.ROW_HEIGHT)
        if self.minimumHeight() != height:
            self.setMinimumHeight(height)

    def _bar_rect(self, index):
        """現在の列数・行数を描画素材へ渡し、棒の位置を求める。"""
        return bar_rect(index, self._rows, self._columns, self.width(), self.ROW_HEIGHT)

    def _draw_tracks(self, painter):
        """番号と消灯部分の描画をdrawingへ渡す。固定画像の保存はcoreに任せる。"""
        draw_bar_tracks(painter, self.rect(),
                        (self._bar_rect(index) for index in range(len(self.values))),
                        (f"{index:02}" for index in range(len(self.values))), self.ROW_HEIGHT)

    def paintEvent(self, event):
        """1つの描画処理で全スレッドを描く。色と値だけをアニメーションする。"""
        self._update_layout()
        key = (len(self.values), self._columns, self.width(), self.height(), self.devicePixelRatioF())
        if key != self._cache_key:
            self._tracks = render_cache.get(
                ("thread-bars-v1", len(self.values), self._columns),
                self.size(), key[-1], self._draw_tracks,
            )
            self._cache_key = key
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self._tracks)
        draw_bar_values(painter,
                        (self._bar_rect(index) for index in range(len(self._display_values))),
                        self._display_values, (usage_color(value) for value in self._display_values),
                        self.ROW_HEIGHT)
        if not self.values:
            draw_bar_placeholder(painter, self.rect(), "WAITING FOR SAMPLES")

    def _advance(self):
        """目標の使用率へ滑らかに近づける。落ち着いたらタイマーを止める。"""
        if not self.isVisible() or self.window().isMinimized():
            self._timer.stop()
            return
        elapsed = min(self._clock.restart() / 1000, .1)
        blend = 1 - math.exp(-elapsed / .3)
        changing = False
        for index, target in enumerate(self.values):
            value = self._display_values[index] + (target - self._display_values[index]) * blend
            if abs(target - value) < .02:
                value = target
            else:
                changing = True
            self._display_values[index] = value
        self.update()
        if not changing:
            self._timer.stop()

    def _sync_animation(self):
        """値に差があるときだけ1つのタイマーを使う。非表示中は動かさない。"""
        changing = self.values != self._display_values
        if self.isVisible() and not self.window().isMinimized() and changing:
            if not self._timer.isActive():
                self._clock.start()
                self._timer.start()
        else:
            self._timer.stop()

    def resizeEvent(self, event):
        """Qtからサイズ変更を受け取ったら、列数と必要な高さを見直す。"""
        super().resizeEvent(event)
        self._update_layout()

    def showEvent(self, event):
        """表示が戻ったとき、値に差があれば補間を再開する。"""
        super().showEvent(event)
        self._sync_animation()

    def hideEvent(self, event):
        """非表示になったらタイマーを止め、描画の負荷を抑える。"""
        super().hideEvent(event)
        self._timer.stop()

    def changeEvent(self, event):
        """最小化・復帰に合わせてアニメーションの状態を確認する。"""
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            self._sync_animation()
