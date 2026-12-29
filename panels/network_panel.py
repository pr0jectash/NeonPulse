"""Network表示領域。CPUと同じくViewの配置とデータ配送を担当する。"""

from PySide6.QtWidgets import QVBoxLayout

from panels.network.main_view import NetworkMainView
from panels.network.traffic_view import NetworkTrafficView
from widgets.decorations.panel_frame import PanelFrame


class NetworkPanel(PanelFrame):
    def __init__(self):
        """中央上段の半分に、現在速度と60秒のグラフを収める。"""
        super().__init__()
        self.main_view = NetworkMainView()
        self.traffic_view = NetworkTrafficView()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)
        layout.addWidget(self.main_view)
        layout.addWidget(self.traffic_view, 1)

    def update_data(self, data):
        """Signalで受け取ったdictを、現在値表示と履歴表示へ渡す。"""
        self.main_view.update_data(data)
        self.traffic_view.update_data(data)
