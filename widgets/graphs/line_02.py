"""グラフ02: 2系列を1つの速度軸に重ねる。CPUのLine01とは独立したデザイン。"""

import math

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtWidgets import QWidget

from config.settings import HISTORY_SECONDS
from config.theme import NETWORK_DOWNLOAD_COLOR, NETWORK_UPLOAD_COLOR
from widgets.render_cache import render_cache
from drawing.graphs_dual import draw_dual_grid, draw_rate_series


class Line02(QWidget):
    def __init__(self, parent=None):
        """2つの実測履歴と、固定グリッド・今回のデータ画像を用意する。Timerは持たない。"""
        super().__init__(parent)
        self.setMinimumSize(140, 120)
        self._download = self._upload = ()
        self._now = 0.0
        self._maximum = 1024.0
        self._revision = 0
        self._grid_key = self._plot_key = None

    def set_history(self, download, upload, now):
        """時刻付きの2系列を受け取り、共通の上限速度を求める。履歴自体は変更しない。"""
        self._download, self._upload = tuple(download), tuple(upload)
        self._now = now
        peak = max((sample.value for samples in (self._download, self._upload)
                    for sample in samples if sample.value is not None
                    and 0 <= now - sample.timestamp <= HISTORY_SECONDS), default=0)
        # 1KiB/s以上の2の累乗へ切り上げる。小さな速度変化では目盛りを作り直さない。
        exponent = max(0, math.ceil(math.log2(max(1, peak * 1.15 / 1024))))
        self._maximum = 1024.0 * 2 ** exponent
        self._revision += 1
        self.update()

    def _draw_grid(self, painter):
        """Widgetの寸法と上限速度を、drawingのグリッド素材へ渡す。"""
        draw_dual_grid(painter, self.rect(), self._area, self._maximum, HISTORY_SECONDS)

    def _draw_plot(self, painter):
        """ダウンロードは実線、アップロードは破線で同じグラフへ描く。"""
        for samples, color, dashed in ((self._download, NETWORK_DOWNLOAD_COLOR, False),
                                       (self._upload, NETWORK_UPLOAD_COLOR, True)):
            draw_rate_series(painter, self._area,
                             ((sample.timestamp, sample.value) for sample in samples),
                             self._now, HISTORY_SECONDS, self._maximum, color, dashed)

    def paintEvent(self, event):
        """グリッドは共通キャッシュ、データ画像は最新の1枚だけを保存して合成する。"""
        key = (self.width(), self.height(), self.devicePixelRatioF(), self._maximum)
        if key != self._grid_key:
            self._area = QRectF(8, 30, self.width() - 16, self.height() - 56)
            self._grid = render_cache.get(("line02-grid-v1", self._maximum, HISTORY_SECONDS),
                                          self.size(), key[2], self._draw_grid)
            self._grid_key = key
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
            self._plot_key = (key, self._revision)
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self._grid)
        painter.drawPixmap(0, 0, self._plot)
