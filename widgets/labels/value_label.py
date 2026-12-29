"""ラベル03: クロックやLoad Averageなど、見出し付きの汎用表示。"""

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout

from config.theme import CYAN, FONT_FAMILY, TEXT_PRIMARY, TEXT_SECONDARY


class ValueLabel(QFrame):
    def __init__(self, title, caption="", parent=None):
        """見出し・値・任意の補足を縦に配置する。単位の整形は呼び出し側が行う。"""
        super().__init__(parent)
        self.setObjectName("valueLabel")
        self.setStyleSheet(f"""
            QFrame#valueLabel {{ background: #0A141B; border: 1px solid #18313C;
                                border-left: 2px solid {CYAN}; border-radius: 3px; }}
            QLabel {{ background: transparent; border: none; }}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 5, 8, 5)
        layout.setSpacing(1)
        self.title_label = QLabel(title)
        self.title_label.setStyleSheet(f"color: {TEXT_SECONDARY}")
        self.title_label.setFont(QFont(FONT_FAMILY, 8))
        self.value_label = QLabel("—")
        self.value_label.setStyleSheet(f"color: {TEXT_PRIMARY}")
        self.value_label.setFont(QFont(FONT_FAMILY, 13))
        layout.addWidget(self.title_label)
        layout.addWidget(self.value_label)
        if caption:
            self.caption_label = QLabel(caption)
            self.caption_label.setStyleSheet(f"color: {TEXT_SECONDARY}")
            self.caption_label.setFont(QFont(FONT_FAMILY, 8))
            layout.addWidget(self.caption_label)

    def set_value(self, text):
        """整形済みの文字列を表示する。同じ表示なら再更新しない。"""
        text = "—" if text is None else str(text)
        if text != self.value_label.text():
            self.value_label.setText(text)
