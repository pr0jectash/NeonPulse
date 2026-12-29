"""GPUクロック専用ラベル。単位の変換と見出しをこの部品へまとめる。"""

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout

from config.theme import CYAN, GPU_CAPTION_FONT_PIXELS, GPU_FONT_FAMILY, GPU_VALUE_FONT_PIXELS, TEXT_PRIMARY, TEXT_SECONDARY


class GpuClockLabel(QFrame):
    def __init__(self):
        """CORE CLOCKと通常の数字を、薄いフレームの中に表示する。"""
        super().__init__()
        self.setObjectName("gpuClock")
        self.setStyleSheet(f"QFrame#gpuClock {{background: #09151C; border: 1px solid #18313C; border-top: 2px solid {CYAN};}}")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(1)
        self.title_label, self.value_label = QLabel("CORE CLOCK"), QLabel("—")
        for label, size, color in ((self.title_label, GPU_CAPTION_FONT_PIXELS, TEXT_SECONDARY),
                                   (self.value_label, GPU_VALUE_FONT_PIXELS, TEXT_PRIMARY)):
            font = QFont(GPU_FONT_FAMILY)
            font.setPixelSize(size)
            label.setFont(font)
            label.setStyleSheet(f"color: {color}; background: transparent; border: none;")
            layout.addWidget(label)

    def set_value(self, mhz):
        """MHzをGHzへ整形する。未取得の値は0GHzに置き換えず「—」で表示する。"""
        text = "—" if mhz is None else f"{mhz / 1000:.2f} GHz"
        if text != self.value_label.text():
            self.value_label.setText(text)
