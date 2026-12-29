"""CPU上段。取得処理を持たず、メーター・2つの汎用ラベル・履歴を組み合わせる。"""

import time

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from config.theme import FONT_FAMILY, TEXT_PRIMARY
from widgets.graphs.line_01 import Line01
from widgets.labels.value_label import ValueLabel
from widgets.meters.circular_01 import Circular01


class CpuMainView(QWidget):
    def __init__(self):
        """円形メーターと情報欄を横に並べ、情報欄の下に履歴グラフを置く。"""
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.name_label = QLabel("CPU / WAITING")
        self.name_label.setFont(QFont(FONT_FAMILY, 11))
        self.name_label.setStyleSheet(f"color: {TEXT_PRIMARY}; background: transparent;")
        self.name_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        layout.addWidget(self.name_label)

        # 画像と同じ配置: 左に円形メーター、右にクロック・平均負荷・折れ線。
        row = QHBoxLayout()
        row.setSpacing(12)
        self.cpu_meter = Circular01()
        self.usage_label = self.cpu_meter.usage_label
        self.temperature_label = self.cpu_meter.temperature_label
        row.addWidget(self.cpu_meter, 1)
        details = QVBoxLayout()
        details.setSpacing(6)
        self.frequency_label = ValueLabel("CLOCK")
        self.load_average_label = ValueLabel("LOAD AVERAGE", "1 / 5 / 15 MIN")
        self.history_graph = Line01()
        details.addWidget(self.frequency_label)
        details.addWidget(self.load_average_label)
        details.addWidget(self.history_graph, 1)
        row.addLayout(details, 1)
        layout.addLayout(row, 1)

    def set_cpu_info(self, info: dict):
        """CPU名を表示する。コア数に依存した固定サイズは使わない。"""
        self.name_label.setText(f"CPU / {info.get('name', 'Unknown CPU')}")
        self.name_label.setToolTip(info.get("name", "Unknown CPU"))

    def update_data(self, data: dict):
        """CpuPanelからの実測値を各部品へ配送する。タイマーやセンサーは作らない。"""
        self.cpu_meter.set_value(data.get("usage"))
        self.cpu_meter.set_temperature(data.get("temperature"))
        frequency = data.get("frequency_mhz")
        self.frequency_label.set_value(None if frequency is None else f"{frequency / 1000:.2f} GHz")
        load = data.get("load_average")
        self.load_average_label.set_value(None if load is None else " / ".join(f"{value:.2f}" for value in load))
        if "usage_history" in data:
            self.history_graph.set_history(data["usage_history"], data.get("timestamp", time.monotonic()))
