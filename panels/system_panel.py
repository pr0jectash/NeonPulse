"""Systemの表示領域。CPUと同じく、各Viewの配置とデータ配送だけを担当する。"""

from PySide6.QtWidgets import QFrame, QVBoxLayout

from panels.system.main_view import SystemMainView
from panels.system.status_view import SystemStatusView
from widgets.decorations.panel_frame import PanelFrame


class SystemPanel(PanelFrame):
    def __init__(self):
        """左上の20%領域にメイン表示と状態表示を収める。背景は共通の枠Widget。"""
        super().__init__()
        self.main_view = SystemMainView()
        self.status_view = SystemStatusView()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(8)
        layout.addWidget(self.main_view, 1)
        divider = QFrame()
        divider.setFixedHeight(1)
        divider.setStyleSheet("background: #18313C;")
        layout.addWidget(divider)
        layout.addWidget(self.status_view)

    def update_data(self, data: dict):
        """MonitorManagerのSignalを受け、日時と稼働情報を各Viewへ渡す。"""
        self.main_view.update_data(data)
        self.status_view.update_data(data)
