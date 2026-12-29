"""GPU画面。上段はGPU負荷とクロック・履歴、下段はVRAM容量と使用率。"""

import time

from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from widgets.graphs.line_03 import Line03
from widgets.labels.gpu.clock_label import GpuClockLabel
from widgets.labels.gpu.name_label import GpuNameLabel
from widgets.labels.gpu.vram_label import VramCapacityLabel
from widgets.meters.circular_03 import Circular03
from widgets.meters.circular_04 import Circular04


class GpuMainView(QWidget):
    def __init__(self):
        """配置画像に合わせて新しいラベル・グラフ・2つのメーターを組み合わせる。"""
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        self.name_label = GpuNameLabel()
        layout.addWidget(self.name_label)
        upper = QHBoxLayout()
        upper.setSpacing(12)
        self.gpu_meter = Circular03()
        upper.addWidget(self.gpu_meter, 1)
        details = QVBoxLayout()
        details.setSpacing(8)
        self.clock_label, self.history_graph = GpuClockLabel(), Line03()
        details.addWidget(self.clock_label)
        details.addWidget(self.history_graph, 1)
        upper.addLayout(details, 1)
        layout.addLayout(upper, 6)
        lower = QHBoxLayout()
        lower.setSpacing(12)
        capacity = QVBoxLayout()
        capacity.setSpacing(4)
        self.vram_total_label = VramCapacityLabel("VRAM TOTAL")
        self.vram_used_label = VramCapacityLabel("VRAM USED")
        capacity.addWidget(self.vram_total_label, 1)
        capacity.addWidget(self.vram_used_label, 1)
        lower.addLayout(capacity, 1)
        self.vram_meter = Circular04()
        lower.addWidget(self.vram_meter, 1)
        layout.addLayout(lower, 5)
        self.vram_meter.color_changed.connect(self.vram_total_label.set_color)
        self.vram_meter.color_changed.connect(self.vram_used_label.set_color)

    def update_data(self, data):
        """GpuPanelからの実測値を部品へ配送する。センサー・描画Timerは持たない。"""
        self.name_label.set_name(data.get("name"), data.get("available", False))
        self.gpu_meter.set_value(data.get("usage"))
        self.gpu_meter.set_temperature(data.get("temperature"))
        self.clock_label.set_value(data.get("frequency_mhz"))
        self.vram_meter.set_value(data.get("vram_usage"))
        self.vram_total_label.set_value(data.get("vram_total_bytes"))
        self.vram_used_label.set_value(data.get("vram_used_bytes"))
        self._sync_capacity_colors()
        if "usage_history" in data:
            self.history_graph.set_history(data["usage_history"], data.get("timestamp", time.monotonic()))

    def _sync_capacity_colors(self):
        """初期状態も含め、容量の数字をVRAMメーターと同じ色にする。"""
        color = self.vram_meter.usage_label.palette().color(self.vram_meter.usage_label.foregroundRole())
        self.vram_total_label.set_color(color)
        self.vram_used_label.set_color(color)
