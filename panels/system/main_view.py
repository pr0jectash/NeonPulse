"""System上段。ブランド名と、時刻・日付のWidgetを組み合わせる。"""

from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from widgets.labels.system.date_label import SystemDateLabel
from widgets.labels.system.name_label import NeonNameLabel
from widgets.labels.system.time_label import SystemTimeLabel


class SystemMainView(QWidget):
    def __init__(self):
        """左に名前、右は日付→時刻の順に配置する。各ラベルのデザインは別ファイル。"""
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)
        self.title_label = NeonNameLabel()
        row.addWidget(self.title_label, 1)
        datetime_column = QVBoxLayout()
        datetime_column.setSpacing(1)
        self.date_label = SystemDateLabel()
        self.time_label = SystemTimeLabel()
        datetime_column.addWidget(self.date_label)
        datetime_column.addWidget(self.time_label)
        row.addLayout(datetime_column, 1)

    def update_data(self, data: dict):
        """日時を日付・時刻の専用ラベルへ渡す。停止通知では表示を消さない。"""
        if "current_time" in data:
            self.date_label.set_datetime(data["current_time"])
            self.time_label.set_datetime(data["current_time"])
