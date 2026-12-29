"""Network下段。送受信の実測履歴を、専用の2系列グラフへ配布する。"""

from PySide6.QtWidgets import QVBoxLayout, QWidget

from widgets.graphs.line_02 import Line02


class NetworkTrafficView(QWidget):
    def __init__(self):
        """グラフ02を1つ置く。CPUのグラフや履歴には依存しない。"""
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.history_graph = Line02()
        layout.addWidget(self.history_graph)

    def update_data(self, data):
        """実測データ更新時だけ、同じ時刻の送信・受信履歴をグラフへ渡す。"""
        if "download_history" in data and "upload_history" in data:
            self.history_graph.set_history(data["download_history"], data["upload_history"], data["timestamp"])
