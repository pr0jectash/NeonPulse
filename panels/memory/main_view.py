"""Memory画面。画像と同じく左に容量、右にSwap込みの使用率メーターを置く。"""

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from config.theme import MEMORY_FONT_FAMILY, TEXT_PRIMARY
from widgets.labels.memory.capacity_label import MemoryCapacityLabel
from widgets.meters.circular_02 import Circular02


class MemoryMainView(QWidget):
    def __init__(self, *, compact=False):
        """2つの容量ラベルと円形メーター02を組み合わせる。センサーTimerは持たない。"""
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        self.title_label = QLabel("MEMORY")
        self.title_label.setFont(QFont(MEMORY_FONT_FAMILY, 10))
        self.title_label.setStyleSheet(f"color: {TEXT_PRIMARY}; background: transparent;")
        layout.addWidget(self.title_label)
        row = QHBoxLayout()
        row.setSpacing(8)
        details = QVBoxLayout()
        details.setSpacing(8 if compact else 12)
        self.total_label = MemoryCapacityLabel("TOTAL RAM", compact=compact)
        self.swap_label = MemoryCapacityLabel("SWAP USED", compact=compact)
        details.addWidget(self.total_label, 1)
        details.addWidget(self.swap_label, 1)
        row.addLayout(details, 4)
        self.memory_meter = Circular02()
        if compact:
            self.memory_meter.setMinimumSize(140, 140)
        row.addWidget(self.memory_meter, 5 if compact else 6)
        layout.addLayout(row, 1)
        # 別のTimerは作らず、公開Signalで容量の数字も現在の補間色へ同期する。
        self.memory_meter.color_changed.connect(self.total_label.set_color)
        self.memory_meter.color_changed.connect(self.swap_label.set_color)

    @staticmethod
    def _capacity(value):
        """バイト容量をGiBへ変換する。未取得ならNoneを返す。"""
        return None if value is None else f"{value / 1024**3:.1f} GiB"

    def update_data(self, data):
        """共通の1秒周期で届く容量・使用率を、表示用の部品へ渡す。"""
        total, used = data.get("ram_total_bytes"), data.get("ram_used_bytes")
        swap_total, swap_used = data.get("swap_total_bytes"), data.get("swap_used_bytes")
        self.total_label.set_values(self._capacity(total), None if used is None else f"IN USE / {self._capacity(used)}")
        self.swap_label.set_values(self._capacity(swap_used), "DISABLED" if swap_total == 0 else (
            None if swap_total is None else f"TOTAL / {self._capacity(swap_total)}"))
        self.memory_meter.set_value(data.get("usage"))
        self._sync_label_colors()

    def _sync_label_colors(self):
        """補間中も容量の数字をメーターと同じ色にする。値の取得は行わない。"""
        color = self.memory_meter.usage_label.palette().color(self.memory_meter.usage_label.foregroundRole())
        self.total_label.set_color(color)
        self.swap_label.set_color(color)

    def showEvent(self, event):
        """表示時に最新の色を反映する。メーターの回転はWidget自身が管理する。"""
        super().showEvent(event)
        self._sync_label_colors()
