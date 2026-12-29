"""Storage表示領域。CPU・Networkと同じPanel→View→Widget構成。"""

from PySide6.QtWidgets import QVBoxLayout

from panels.storage.devices_view import StorageDevicesView
from panels.storage.main_view import StorageMainView
from widgets.decorations.panel_frame import PanelFrame


class StoragePanel(PanelFrame):
    def __init__(self):
        """上段のRead/Write表示と、下段の容量・I/O発光表示を組み合わせる。"""
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)
        self.main_view = StorageMainView()
        self.devices_view = StorageDevicesView()
        layout.addWidget(self.main_view)
        layout.addWidget(self.devices_view, 1)

    def update_data(self, data):
        """MonitorManagerが配信する同じ取得区間のデータを両Viewへ渡す。"""
        self.main_view.update_data(data)
        self.devices_view.update_data(data)
