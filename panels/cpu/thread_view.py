"""CPU下段。全論理CPUの値を1つの横棒Widgetへ渡す。"""

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QLabel, QScrollArea, QVBoxLayout, QWidget

from config.theme import FONT_FAMILY, TEXT_SECONDARY
from widgets.bars.thread_bars import ThreadBars


class CpuThreadView(QWidget):
    def __init__(self):
        """スレッド数の見出しと、全横棒を収めるスクロール領域を作る。"""
        super().__init__()
        self.thread_usages = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        self.status_label = QLabel("LOGICAL THREADS / WAITING")
        self.status_label.setFont(QFont(FONT_FAMILY, 8))
        self.status_label.setStyleSheet(f"color: {TEXT_SECONDARY}; background: transparent;")
        layout.addWidget(self.status_label)
        self.bars = ThreadBars()
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll_area.setStyleSheet("QScrollArea {border: none; background: #05080A;}")
        self.scroll_area.setWidget(self.bars)
        layout.addWidget(self.scroll_area, 1)

    def update_data(self, per_cpu: list[float]):
        """元データをコピーして保持する。多い場合もスクロールで全件を表示できる。"""
        self.thread_usages = per_cpu.copy()
        self.bars.set_values(self.thread_usages)
        text = f"LOGICAL THREADS / {len(per_cpu):02} CHANNELS" if per_cpu else "LOGICAL THREADS / N/A"
        if text != self.status_label.text():
            self.status_label.setText(text)
