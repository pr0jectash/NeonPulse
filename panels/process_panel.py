"""Process領域。MonitorManagerの実測一覧をViewへ配送する。"""

from PySide6.QtWidgets import QVBoxLayout

from panels.process.main_view import ProcessMainView
from widgets.decorations.panel_frame import PanelFrame


class ProcessPanel(PanelFrame):
    def __init__(self):
        """中央下段へプロセス一覧を収める。センサー取得や並べ替えは行わない。"""
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 6, 12, 8)
        self.main_view = ProcessMainView()
        layout.addWidget(self.main_view)

    def update_data(self, data):
        """共通の1秒周期で届く一覧を表示Viewへ渡す。"""
        self.main_view.update_data(data)
