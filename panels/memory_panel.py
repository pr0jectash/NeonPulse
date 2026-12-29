"""Memory領域。取得データをMemoryMainViewへ配送し、レイアウトを管理する。"""

from PySide6.QtWidgets import QVBoxLayout

from panels.memory.main_view import MemoryMainView
from widgets.decorations.panel_frame import PanelFrame


class MemoryPanel(PanelFrame):
    def __init__(self, *, compact=False):
        """右上のMemory領域に、容量と円形メーターのViewを置く。"""
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12 if compact else 16, 12, 12, 12)
        self.main_view = MemoryMainView(compact=compact)
        layout.addWidget(self.main_view)

    def update_data(self, data):
        """MonitorManagerのSignalから届く実測値をViewへ渡す。"""
        self.main_view.update_data(data)
