"""Network専用の速度ラベル。送受信の色・見出しを外から指定できる。"""

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QLabel, QSizePolicy, QVBoxLayout, QWidget

from config.theme import NETWORK_FONT_FAMILY, NETWORK_RATE_FONT_PIXELS
from utils.formatter import format_rate


class NetworkRateLabel(QWidget):
    def __init__(self, title, color, parent=None):
        """小さな見出しと大きな速度を縦に配置する。データ取得は行わない。"""
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 3, 4, 3)
        layout.setSpacing(3)
        self.title_label = QLabel(title)
        self.value_label = QLabel("—")
        for label, pixels in ((self.title_label, 10), (self.value_label, NETWORK_RATE_FONT_PIXELS)):
            font = QFont(NETWORK_FONT_FAMILY)
            font.setPixelSize(pixels)
            label.setFont(font)
            label.setStyleSheet(f"color: {color}; background: transparent;")
            label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            layout.addWidget(label)

    def set_value(self, bytes_per_second):
        """バイト毎秒を表示用の単位へ変換する。同じ表示なら更新しない。"""
        text = format_rate(bytes_per_second)
        if self.value_label.text() != text:
            self.value_label.setText(text)
