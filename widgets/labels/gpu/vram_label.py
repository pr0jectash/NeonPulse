"""VRAM容量の専用ラベル。総容量・使用量の両方に同じクラスを使う。"""

from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import QLabel, QSizePolicy, QVBoxLayout, QWidget

from config.theme import GPU_CAPTION_FONT_PIXELS, GPU_FONT_FAMILY, GPU_VALUE_FONT_PIXELS, TEXT_SECONDARY


class VramCapacityLabel(QWidget):
    def __init__(self, title):
        """見出しと容量を分けて作り、Viewで配置や用途を選べるようにする。"""
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(2)
        self.title_label, self.value_label = QLabel(title), QLabel("—")
        for label, size in ((self.title_label, GPU_CAPTION_FONT_PIXELS), (self.value_label, GPU_VALUE_FONT_PIXELS)):
            font = QFont(GPU_FONT_FAMILY)
            font.setPixelSize(size)
            label.setFont(font)
            label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            label.setStyleSheet("background: transparent;")
            layout.addWidget(label)
        self.title_label.setStyleSheet(f"color: {TEXT_SECONDARY}; background: transparent;")

    def set_value(self, byte_count):
        """バイト容量をGiBへ変換する。使用量も総容量も同じ入口で表示する。"""
        text = "—" if byte_count is None else f"{byte_count / 1024**3:.2f} GiB"
        if text != self.value_label.text():
            self.value_label.setText(text)

    def set_color(self, color):
        """VRAMメーターと同じ補間色で容量の数字を表示する。"""
        palette = self.value_label.palette()
        shade = QColor(color)
        if palette.color(self.value_label.foregroundRole()) != shade:
            palette.setColor(self.value_label.foregroundRole(), shade)
            self.value_label.setPalette(palette)
