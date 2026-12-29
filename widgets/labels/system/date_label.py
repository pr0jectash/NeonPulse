"""System専用の日付ラベル。書式・色・フォントを時刻と別に変更できる。"""

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QLabel

from config.theme import SYSTEM_DATE_COLOR, SYSTEM_DATE_FONT_FAMILY, SYSTEM_DATE_FONT_PIXELS


class SystemDateLabel(QLabel):
    def __init__(self, parent=None):
        """configのフォントで、右揃えの大きな日付表示を作る。"""
        super().__init__(parent)
        font = QFont(SYSTEM_DATE_FONT_FAMILY)
        font.setPixelSize(SYSTEM_DATE_FONT_PIXELS)
        self.setFont(font)
        self.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.setStyleSheet(f"color: {SYSTEM_DATE_COLOR}; background: transparent;")
        self.set_datetime(None)

    def set_datetime(self, value):
        """受け取った日時の日付だけ表示する。日付が同じなら再設定しない。"""
        text = "----.--.--" if value is None else value.strftime("%Y.%m.%d")
        if self.text() != text:
            self.setText(text)
