"""Storage専用のRead/Writeラベル。発光する文字と通常の速度表示を分ける。"""

from PySide6.QtGui import QFont, QPainter
from PySide6.QtWidgets import QLabel, QSizePolicy, QVBoxLayout, QWidget

from config.theme import STORAGE_FONT_FAMILY, STORAGE_RATE_FONT_PIXELS, TEXT_PRIMARY
from widgets.render_cache import render_cache
from drawing.text import draw_neon_text, neon_text_paths
from utils.formatter import format_rate


class StorageNeonHeading(QWidget):
    def __init__(self, text, color, parent=None):
        """Read/Writeのネオン文字を用意する。点滅やアニメーションTimerは持たない。"""
        super().__init__(parent)
        self.text, self.color = text, color
        self.setFixedHeight(42)
        self.setMinimumWidth(70)
        self._cache_key = None
        self._font = QFont(STORAGE_FONT_FAMILY)
        self._font.setPixelSize(18)

    def _draw(self, painter):
        """System名と同じネオン描画素材を使い、Read/Write全体を点灯させる。"""
        stable, _ = neon_text_paths(self.text, self._font, self.rect(), -1)
        draw_neon_text(painter, stable, self.color)

    def paintEvent(self, event):
        """フォント・色・寸法を含むキーで静的な発光画像を共有する。"""
        key = (self.size(), self.devicePixelRatioF())
        if key != self._cache_key:
            self._image = render_cache.get(("storage-heading-v1", self.text, self.color, self._font.toString()),
                                          self.size(), key[1], self._draw)
            self._cache_key = key
        QPainter(self).drawPixmap(0, 0, self._image)


class StorageRateLabel(QWidget):
    def __init__(self, title, color, parent=None):
        """上に発光する文字、下に通常の数字を置く。ReadとWriteで同じクラスを使う。"""
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.title_label = StorageNeonHeading(title, color)
        self.value_label = QLabel("—")
        font = QFont(STORAGE_FONT_FAMILY)
        font.setPixelSize(STORAGE_RATE_FONT_PIXELS)
        self.value_label.setFont(font)
        self.value_label.setStyleSheet(f"color: {TEXT_PRIMARY}; background: transparent; padding-left: 8px;")
        self.value_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        layout.addWidget(self.title_label)
        layout.addWidget(self.value_label)

    def set_value(self, value):
        """bytes/secondを通常の数字で表示する。同じ文字列なら再設定しない。"""
        text = format_rate(value)
        if text != self.value_label.text():
            self.value_label.setText(text)
