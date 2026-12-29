"""System専用の稼働時間ラベル。既存のUptimeLabelと独立したデザイン。"""

import math

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QLabel

from config.theme import SYSTEM_UPTIME_COLOR, SYSTEM_UPTIME_FONT_FAMILY, SYSTEM_UPTIME_FONT_PIXELS


class SystemUptimeLabel(QLabel):
    def __init__(self, parent=None):
        """configからフォント・色を設定し、1行の稼働時間表示を作る。"""
        super().__init__(parent)
        font = QFont(SYSTEM_UPTIME_FONT_FAMILY)
        font.setPixelSize(SYSTEM_UPTIME_FONT_PIXELS)
        self.setFont(font)
        self.setStyleSheet(f"color: {SYSTEM_UPTIME_COLOR}; background: transparent;")
        self.set_seconds(None)

    def set_seconds(self, seconds):
        """稼働秒数を日・時・分・秒に分け、値が変わったときだけ表示を更新する。"""
        text = "UPTIME / —"
        if seconds is not None and math.isfinite(seconds):
            days, remainder = divmod(max(0, int(seconds)), 86400)
            hours, remainder = divmod(remainder, 3600)
            minutes, seconds = divmod(remainder, 60)
            text = f"UPTIME / {days:02}d {hours:02}:{minutes:02}:{seconds:02}"
        if self.text() != text:
            self.setText(text)
