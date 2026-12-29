"""ラベル02: 温度。センサーがない環境でも未取得の表示を返す。"""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QLabel

from config.theme import CYAN, FONT_FAMILY


class TemperatureLabel(QLabel):
    def __init__(self, parent=None):
        """メーター内部に置く温度表示を準備する。初期値は未取得とする。"""
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFont(QFont(FONT_FAMILY, 11))
        self.setStyleSheet("background: transparent;")
        self.set_value(None)

    def set_value(self, value, color=None):
        """温度とメーターの共通色を受け取る。色の基準は温度ではなく使用率。"""
        text = "TEMP  — °C" if value is None else f"TEMP  {value:.1f} °C"
        if text != self.text():
            self.setText(text)
        palette = self.palette()
        shade = QColor(CYAN if color is None else color)
        if palette.color(QPalette.ColorRole.WindowText) != shade:
            palette.setColor(QPalette.ColorRole.WindowText, shade)
            self.setPalette(palette)
