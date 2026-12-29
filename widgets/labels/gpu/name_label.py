"""GPU名専用ラベル。長い名前も画面幅を押し広げずに省略表示する。"""

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QLabel, QSizePolicy

from config.theme import GPU_FONT_FAMILY, GPU_NAME_FONT_PIXELS, TEXT_PRIMARY


class GpuNameLabel(QLabel):
    def __init__(self):
        """名前の全文を別に保持し、configのフォントで見出しを表示する。"""
        super().__init__()
        font = QFont(GPU_FONT_FAMILY)
        font.setPixelSize(GPU_NAME_FONT_PIXELS)
        self.setFont(font)
        self.setStyleSheet(f"color: {TEXT_PRIMARY}; background: transparent;")
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.set_name(None, False)

    def set_name(self, name, available=True):
        """機器名と取得状態を表示する。省略された名前の全文はTooltipで読める。"""
        self._full_text = f"GPU / {name or 'UNAVAILABLE'}"
        if name and not available:
            self._full_text += " / UNAVAILABLE"
        self.setToolTip(self._full_text)
        self._fit_text()

    def _fit_text(self):
        """現在の幅に収まるところまで文字を省略する。改行で高さを増やさない。"""
        self.setText(self.fontMetrics().elidedText(self._full_text, Qt.TextElideMode.ElideRight, self.width()))

    def resizeEvent(self, event):
        """表示領域が変わったら同じ全文を新しい幅に合わせて表示する。"""
        super().resizeEvent(event)
        self._fit_text()
