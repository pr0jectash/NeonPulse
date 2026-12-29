"""Storage上段。見出しとRead/Writeの専用ラベルを配置する。"""

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from config.theme import STORAGE_FONT_FAMILY, STORAGE_READ_COLOR, STORAGE_WRITE_COLOR, TEXT_PRIMARY
from widgets.labels.storage.rate_label import StorageRateLabel


class StorageMainView(QWidget):
    def __init__(self):
        """最上段にSTORAGE、その下にRead/Writeと速度を並べる。取得処理は持たない。"""
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.title_label = QLabel("STORAGE")
        self.title_label.setFont(QFont(STORAGE_FONT_FAMILY, 10))
        self.title_label.setStyleSheet(f"color: {TEXT_PRIMARY}; background: transparent;")
        layout.addWidget(self.title_label)
        rates = QHBoxLayout()
        rates.setSpacing(6)
        self.read_label = StorageRateLabel("Read", STORAGE_READ_COLOR)
        self.write_label = StorageRateLabel("Write", STORAGE_WRITE_COLOR)
        rates.addWidget(self.read_label, 1)
        rates.addWidget(self.write_label, 1)
        layout.addLayout(rates)

    def update_data(self, data):
        """物理ディスクを合算したRead/Write速度をラベルへ渡す。"""
        self.read_label.set_value(data.get("read_bps"))
        self.write_label.set_value(data.get("write_bps"))
