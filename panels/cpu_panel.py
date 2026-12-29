from PySide6.QtWidgets import QFrame, QVBoxLayout
from widgets.decorations.panel_frame import PanelFrame

from panels.cpu.main_view import CpuMainView
from panels.cpu.thread_view import CpuThreadView

class CpuPanel(PanelFrame):

    def __init__(self):
        """CPU上段・スレッド下段のViewを作り、上下に等しく配置する。"""
        super().__init__()
        # 他のパネルと同じ背景・枠・四隅のアクセントをPanelFrameから継承する。

        # CPU表示領域
        self.main_view = CpuMainView()
        self.thread_view = CpuThreadView()

        # TODO layout共通化　引数をsettingsに記述
        # 上下50:50
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        layout.addWidget(self.main_view, 1)
        divider = QFrame()
        divider.setFixedHeight(1)
        divider.setStyleSheet("background: #18313C;")
        layout.addWidget(divider)
        layout.addWidget(self.thread_view, 1)

    def set_cpu_info(self, info: dict):
        """CPUの固定情報を表示側に渡す"""

        self.main_view.set_cpu_info(info)

    def update_data(self, data: dict):
        """ 
            main_windowで呼ばれる関数。conectしてるのでここに記載のデータが渡る。
            MonitorManagerから受け取った値を各Viewへ渡す
        """

        self.main_view.update_data(data)
        self.thread_view.update_data(data.get("per_cpu", []))
