"""Codexパネル。Coreからのデータを専用Viewへ渡す。"""

from PySide6.QtWidgets import QVBoxLayout

from config.theme import CODEX_ACCENT_COLOR
from panels.codex.main_view import CodexMainView
from widgets.decorations.panel_frame import PanelFrame


class CodexPanel(PanelFrame):
    def __init__(self):
        """右上半分の幅に収め、他と同じ共通パネル枠を付ける。"""
        super().__init__(accent=CODEX_ACCENT_COLOR)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        self.main_view = CodexMainView()
        layout.addWidget(self.main_view)

    def update_data(self, data):
        """MonitorManager.chat_gpt_updatedの値を表示する。Widget側では通信しない。"""
        self.main_view.update_data(data)
