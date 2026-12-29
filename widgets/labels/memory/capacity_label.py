"""Memory左側の容量表示。値を取得せず、見出し・容量・補足を独立に配置する。"""

from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import QLabel, QSizePolicy, QVBoxLayout, QWidget

from config.theme import (MEMORY_CAPACITY_FONT_PIXELS, MEMORY_CAPTION_FONT_PIXELS, MEMORY_FONT_FAMILY,
                          MEMORY_COMPACT_VALUE_FONT_PIXELS, MEMORY_COMPACT_CAPTION_FONT_PIXELS, TEXT_SECONDARY)


class MemoryCapacityLabel(QWidget):
    def __init__(self, title, parent=None, *, compact=False):
        """RAM総容量とSwap使用量に共用する、3段の専用ラベルを作る。"""
        super().__init__(parent)
        layout = QVBoxLayout(self)
        # Memoryが画面の高さ34%でも2組を収められるよう、上下の余白を控えめにする。
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)
        self.title_label = QLabel(title)
        self.value_label = QLabel("—")
        self.caption_label = QLabel("—")
        caption_pixels = MEMORY_COMPACT_CAPTION_FONT_PIXELS if compact else MEMORY_CAPTION_FONT_PIXELS
        value_pixels = MEMORY_COMPACT_VALUE_FONT_PIXELS if compact else MEMORY_CAPACITY_FONT_PIXELS
        for label, pixels in ((self.title_label, caption_pixels), (self.value_label, value_pixels),
                              (self.caption_label, caption_pixels)):
            font = QFont(MEMORY_FONT_FAMILY)
            font.setPixelSize(pixels)
            label.setFont(font)
            label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            label.setStyleSheet("background: transparent;")
            layout.addWidget(label)
        self.title_label.setStyleSheet(f"color: {TEXT_SECONDARY}; background: transparent;")
        self.caption_label.setStyleSheet(f"color: {TEXT_SECONDARY}; background: transparent;")

    def set_values(self, value, caption):
        """整形済みの容量と補足を表示する。同じ文字列なら再設定しない。"""
        for label, text in ((self.value_label, value), (self.caption_label, caption)):
            text = "—" if text is None else text
            if label.text() != text:
                label.setText(text)

    def set_color(self, color):
        """メーターの補間色で容量の数字も表示する。見出しと補足は固定の色を保つ。"""
        palette = self.value_label.palette()
        role = self.value_label.foregroundRole()
        if palette.color(role) != QColor(color):
            palette.setColor(role, QColor(color))
            self.value_label.setPalette(palette)
