"""グラフ01: タイマーを持たず、受け取った実測履歴だけを描く。"""

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtWidgets import QWidget

from config.settings import HISTORY_SECONDS
from widgets.render_cache import render_cache
from drawing.graphs import draw_history_grid, draw_history_series


class Line01(QWidget):
    def __init__(self, parent=None):
        """履歴の受け取り口と、固定背景・データ画像のキャッシュを準備する。"""
        super().__init__(parent)
        self.setMinimumSize(140, 92)
        self._samples = ()
        self._now = 0.0
        self._revision = 0
        self._cache_key = None
        self._plot_key = None

    def set_history(self, samples, now):
        """MonitorManagerが作った履歴のコピーを受け取る。取得値を補間・捏造しない。"""
        self._samples = tuple(samples)
        self._now = now
        self._revision += 1
        self.update()

    def _draw_grid(self, painter):
        """固定グリッドの素材を呼ぶ。キャッシュの寿命はWidgetが管理する。"""
        draw_history_grid(painter, self.rect(), self._area, HISTORY_SECONDS,
                          f"USAGE / LAST {HISTORY_SECONDS:g}s")

    def _draw_plot(self, painter):
        """履歴クラスを汎用の(時刻, 値)へ変換し、描画素材へ渡す。"""
        samples = ((sample.timestamp, sample.value) for sample in self._samples)
        draw_history_series(painter, self._area, samples, self._now, HISTORY_SECONDS)

    def paintEvent(self, event):
        """固定グリッドと、今回のデータを描いた1枚だけを保持して合成する。"""
        key = (self.width(), self.height(), self.devicePixelRatioF())
        if key != self._cache_key:
            self._area = QRectF(33, 23, self.width() - 44, self.height() - 45)
            self._grid = render_cache.get("line01-grid-v1", self.size(), key[2], self._draw_grid)
            self._cache_key = key
        if (key, self._revision) != self._plot_key:
            # データ画像は共通LRUへ積まず、現在の1枚のみ。毎フレームの描き直しもしない。
            self._plot = QPixmap(self._grid.size())
            self._plot.setDevicePixelRatio(key[2])
            self._plot.fill(Qt.GlobalColor.transparent)
            plot_painter = QPainter(self._plot)
            plot_painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            self._draw_plot(plot_painter)
            plot_painter.end()
            self._plot_key = (key, self._revision)
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self._grid)
        painter.drawPixmap(0, 0, self._plot)
