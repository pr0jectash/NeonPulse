"""ラベル01: 使用率。CPUやGPUの取得処理は持たない。"""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QLabel

from config.theme import CYAN, FONT_FAMILY


class UsageLabel(QLabel):
    def __init__(self, parent=None):
        """中央揃えの使用率表示を作る。親はメーターなどから指定できる。"""
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFont(QFont(FONT_FAMILY, 20))
        self.setStyleSheet("background: transparent;")
        self.set_value(None)

    def set_value(self, value, color=None):
        """使用率と表示色を受け取る。Noneなら未取得と分かる表示にする。"""
        text = "— %" if value is None else f"{value:.1f}%"
        if text != self.text():
            self.setText(text)
        palette = self.palette()
        shade = QColor(CYAN if color is None else color)
        if palette.color(QPalette.ColorRole.WindowText) != shade:
            palette.setColor(QPalette.ColorRole.WindowText, shade)
            self.setPalette(palette)
