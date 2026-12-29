"""GPUパネル。取得と描画を分離し、GpuMainViewへデータを渡す。"""

from PySide6.QtWidgets import QVBoxLayout

from panels.gpu.main_view import GpuMainView
from widgets.decorations.panel_frame import PanelFrame


class GpuPanel(PanelFrame):
    def __init__(self):
        """右下66%の領域へGPU Viewを配置する。CPUと同じPanel → View構成。"""
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 12, 12)
        self.main_view = GpuMainView()
        layout.addWidget(self.main_view)

    def update_data(self, data):
        """MonitorManagerから届く1秒ごとのGPUデータをViewへ渡す。"""
        self.main_view.update_data(data)
