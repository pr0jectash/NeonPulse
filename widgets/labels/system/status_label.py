"""System専用の監視状態ラベル。ほかの状態表示と独立して見た目を変更できる。"""

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QLabel

from config.theme import (
    SYSTEM_STATUS_COLOR, SYSTEM_STATUS_FONT_FAMILY, SYSTEM_STATUS_FONT_PIXELS, TEXT_SECONDARY,
)


class SystemStatusLabel(QLabel):
    def __init__(self, parent=None):
        """configのフォントを使い、監視状態を右揃えで表示する。"""
        super().__init__(parent)
        font = QFont(SYSTEM_STATUS_FONT_FAMILY)
        font.setPixelSize(SYSTEM_STATUS_FONT_PIXELS)
        self.setFont(font)
        self.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.setToolTip("ONLINE: NeonPulseの定期監視中 / PAUSED: 定期監視停止中")
        self._status = None
        self.set_status("PAUSED")

    def set_status(self, status):
        """MonitorManagerの状態を受け取る。同じ状態ならスタイルの再設定を省く。"""
        status = status if status in ("ONLINE", "PAUSED") else "UNKNOWN"
        if self._status == status:
            return
        self._status = status
        color = SYSTEM_STATUS_COLOR if status == "ONLINE" else TEXT_SECONDARY
        self.setText(f"● SYSTEM / {status}")
        self.setStyleSheet(f"color: {color}; background: transparent;")
