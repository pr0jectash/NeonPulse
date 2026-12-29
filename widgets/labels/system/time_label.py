"""System専用の時刻ラベル。表示は担当するが、自分で時間を取得しない。"""

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QLabel

from config.theme import SYSTEM_TIME_COLOR, SYSTEM_TIME_FONT_FAMILY, SYSTEM_TIME_FONT_PIXELS


class SystemTimeLabel(QLabel):
    def __init__(self, parent=None):
        """configのフォントで時刻表示を作る。日付の下へ置くのはViewの担当。"""
        super().__init__(parent)
        font = QFont(SYSTEM_TIME_FONT_FAMILY)
        font.setPixelSize(SYSTEM_TIME_FONT_PIXELS)
        self.setFont(font)
        self.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.setStyleSheet(f"color: {SYSTEM_TIME_COLOR}; background: transparent;")
        self.set_datetime(None)

    def set_datetime(self, value):
        """日時から時・分・秒を表示する。同じ秒ならラベルを更新しない。"""
        text = "--:--:--" if value is None else value.strftime("%H:%M:%S")
        if self.text() != text:
            self.setText(text)
