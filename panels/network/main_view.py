"""Network上段。インターフェース名と現在のダウンロード・アップロード速度を表示。"""

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from config.theme import (
    NETWORK_DOWNLOAD_COLOR, NETWORK_FONT_FAMILY, NETWORK_UPLOAD_COLOR, TEXT_PRIMARY, TEXT_SECONDARY,
)
from widgets.labels.network.rate_label import NetworkRateLabel


class NetworkMainView(QWidget):
    def __init__(self):
        """見出しと2種類の速度ラベルを作る。センサーやTimerは持たない。"""
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        header = QHBoxLayout()
        self.title_label = QLabel("NETWORK")
        self.title_label.setFont(QFont(NETWORK_FONT_FAMILY, 10))
        self.title_label.setStyleSheet(f"color: {TEXT_PRIMARY}; background: transparent;")
        self.interface_label = QLabel("WAITING")
        self.interface_label.setFont(QFont(NETWORK_FONT_FAMILY, 8))
        self.interface_label.setStyleSheet(f"color: {TEXT_SECONDARY}; background: transparent;")
        self.interface_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        header.addWidget(self.title_label)
        header.addWidget(self.interface_label, 1)
        layout.addLayout(header)
        rates = QHBoxLayout()
        rates.setSpacing(8)
        self.download_label = NetworkRateLabel("↓ DOWNLOAD / RX", NETWORK_DOWNLOAD_COLOR)
        self.upload_label = NetworkRateLabel("↑ UPLOAD / TX", NETWORK_UPLOAD_COLOR)
        rates.addWidget(self.download_label, 1)
        rates.addWidget(self.upload_label, 1)
        layout.addLayout(rates)

    def update_data(self, data):
        """MonitorManagerからの速度を渡し、対象インターフェース名を表示する。"""
        self.download_label.set_value(data.get("download_bps"))
        self.upload_label.set_value(data.get("upload_bps"))
        text = " / ".join(data.get("interfaces", ())) or "NO INTERFACE"
        if text != self.interface_label.text():
            self.interface_label.setText(text)
            self.interface_label.setToolTip(text)
