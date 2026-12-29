"""GPU用の新しい履歴グラフ。取得値が届くたびにだけ現在画像を更新する。"""

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtWidgets import QWidget

from config.settings import HISTORY_SECONDS
from widgets.render_cache import render_cache
from drawing.graphs_gpu import draw_gpu_history_grid, draw_gpu_history_series


class Line03(QWidget):
    def __init__(self):
        """固定方眼・履歴画像・実測履歴を用意する。グラフにはTimerを置かない。"""
        super().__init__()
        self.setMinimumSize(150, 105)
        self._samples, self._now, self._revision = (), 0.0, 0
        self._cache_key = self._plot_key = None

    def set_history(self, samples, now):
        """Coreの60秒履歴を受け取る。FPS補間値は記録しない。"""
        self._samples, self._now = tuple(samples), now
        self._revision += 1
        self.update()

    def _draw_grid(self, painter):
        """固定の100%目盛りと方眼を描画素材へ渡す。"""
        draw_gpu_history_grid(painter, self.rect(), self._area, HISTORY_SECONDS)

    def _draw_plot(self, painter):
        """履歴の読み取り専用コピーを、汎用の時刻・値へ変換して渡す。"""
        draw_gpu_history_series(painter, self._area,
                                ((sample.timestamp, sample.value) for sample in self._samples),
                                self._now, HISTORY_SECONDS)

    def paintEvent(self, event):
        """方眼は共通キャッシュ、変化する折れ線は最新の1枚だけ保存して合成する。"""
        key = (self.width(), self.height(), self.devicePixelRatioF())
        if key != self._cache_key:
            self._area = QRectF(30, 23, self.width() - 38, self.height() - 45)
            self._grid = render_cache.get(("line03-gpu-v1", HISTORY_SECONDS), self.size(), key[2], self._draw_grid)
            self._cache_key = key
        if (key, self._revision) != self._plot_key:
            self._plot = QPixmap(self._grid.size())
            self._plot.setDevicePixelRatio(key[2])
            self._plot.fill(Qt.GlobalColor.transparent)
            painter = QPainter(self._plot)
            try:
                painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                self._draw_plot(painter)
            finally:
                painter.end()
            self._plot_key = key, self._revision
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self._grid)
        painter.drawPixmap(0, 0, self._plot)
        painter.end()
