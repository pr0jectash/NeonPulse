"""固定の描画を再利用する、容量上限付きの共通キャッシュ。

QtのGUIスレッドから使う。動く値や履歴全体をキーにせず、固定模様だけを保存する。
"""

from collections import OrderedDict
import math

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPixmap

from config.settings import DRAW_CACHE_BYTES


class RenderCache:
    """直近に使った画像を優先して残す。上限を超えたら古い画像から捨てる。"""

    def __init__(self, max_bytes=DRAW_CACHE_BYTES):
        """保存順と画像サイズの合計を管理する。画像はGUIスレッドで扱う。"""
        self.max_bytes = max_bytes
        self._images = OrderedDict()
        self.used_bytes = 0

    def get(self, key, size, ratio, draw):
        """固定模様を取得する。未登録ならdraw(painter)で一度だけ描いて保存する。"""
        cache_key = (key, size.width(), size.height(), ratio)
        if cache_key in self._images:
            image, _ = self._images[cache_key]
            self._images.move_to_end(cache_key)
            return image

        image = QPixmap(math.ceil(size.width() * ratio), math.ceil(size.height() * ratio))
        image.setDevicePixelRatio(ratio)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            draw(painter)
        finally:
            painter.end()

        cost = image.width() * image.height() * max(1, image.depth() // 8)
        # 大きすぎる画像は今回の描画だけに使い、キャッシュには入れない。
        if cost <= self.max_bytes:
            while self._images and self.used_bytes + cost > self.max_bytes:
                _, (_, old_cost) = self._images.popitem(last=False)
                self.used_bytes -= old_cost
            self._images[cache_key] = (image, cost)
            self.used_bytes += cost
        return image

    @staticmethod
    def tint(mask, color):
        """白い模様の透明度を保ち、指定色に染める。元の共有画像は変更しない。

        色ごとの画像を共通キャッシュに貯めない。Widget側で現在の1枚だけを保持する。
        """
        image = QPixmap(mask)
        painter = QPainter(image)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        painter.fillRect(image.rect(), QColor(color))
        painter.end()
        return image

    def clear(self):
        """保存済みの画像を解放する。テーマを変更する場合にも使える。"""
        self._images.clear()
        self.used_bytes = 0


render_cache = RenderCache()
