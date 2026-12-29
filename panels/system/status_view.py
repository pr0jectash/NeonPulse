"""System下段。稼働時間とNeonPulseの監視状態を表示する。"""

from PySide6.QtWidgets import QHBoxLayout, QWidget

from widgets.labels.system.status_label import SystemStatusLabel
from widgets.labels.system.uptime_label import SystemUptimeLabel


class SystemStatusView(QWidget):
    def __init__(self):
        """左にUptime、右に監視状態を置く。個別のセンサーやTimerは持たない。"""
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)
        self.uptime_label = SystemUptimeLabel()
        self.status_label = SystemStatusLabel()
        row.addWidget(self.uptime_label, 1)
        row.addWidget(self.status_label, 1)

    def update_data(self, data: dict):
        """取得値と状態を配送する。停止時の部分的な通知にも対応する。"""
        if "uptime_seconds" in data:
            self.uptime_label.set_seconds(data["uptime_seconds"])
        if "status" in data:
            self.status_label.set_status(data["status"])
