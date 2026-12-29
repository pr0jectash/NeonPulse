"""5時間枠・週間枠で共用する、見出し・残量・バー・リセット日時のWidget。"""

from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from config.theme import CODEX_CAPTION_FONT_PIXELS, CODEX_FONT_FAMILY, CODEX_VALUE_FONT_PIXELS, TEXT_SECONDARY
from widgets.bars.quota_bar import QuotaBar


def quota_label(text, pixels, color=TEXT_SECONDARY):
    """文字の配置をView側で組み替えられる、共通フォントのラベルを作る。"""
    label = QLabel(text)
    font = QFont(CODEX_FONT_FAMILY)
    font.setPixelSize(pixels)
    label.setFont(font)
    label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
    label.setStyleSheet(f"color: {color}; background: transparent;")
    return label


def set_text(label, text):
    """変化した文字だけ更新し、毎秒の不要なレイアウト計算を避ける。"""
    if label.text() != text:
        label.setText(text)


def reset_text(timestamp, zone, *, weekly=False):
    """Unix秒を指定タイムゾーンへ変換する。変換できなければ日時を捏造しない。"""
    if timestamp is not None:
        try:
            date = datetime.fromtimestamp(timestamp, zone)
            return "RESET " + date.strftime("%m/%d %H:%M %Z" if weekly else "%H:%M %Z")
        except (ValueError, OSError, OverflowError, TypeError):
            pass
    return "RESET —"


class QuotaWindow(QWidget):
    def __init__(self, title, accent, zone, *, weekly=False):
        """上下どちらの枠にも使えるよう、表示期間と配色だけ受け取る。"""
        super().__init__()
        self._zone, self._weekly = zone, weekly
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)
        header = QHBoxLayout()
        self.title_label = quota_label(title, CODEX_CAPTION_FONT_PIXELS)
        self.value_label = quota_label("—", CODEX_VALUE_FONT_PIXELS, accent)
        # 初回取得直後も「—」の幅のまま文字が切れないよう、最大表示分を確保する。
        self.value_label.setMinimumWidth(self.value_label.fontMetrics().horizontalAdvance("100% LEFT"))
        self.value_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.value_label.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        header.addWidget(self.title_label, 1)
        header.addWidget(self.value_label)
        layout.addLayout(header)
        self.bar = QuotaBar(accent)
        self.bar.setFixedHeight(16)
        layout.addWidget(self.bar)
        self.reset_label = quota_label("RESET —", CODEX_CAPTION_FONT_PIXELS)
        layout.addWidget(self.reset_label)
        layout.addStretch(1)

    def set_window(self, window, *, muted=False):
        """取得済みの割合とリセット時刻を表示する。古い値は薄くして区別する。"""
        value = window.get("remaining_percent") if isinstance(window, dict) else None
        self.bar.set_value(value, muted=muted)
        set_text(self.value_label, "—" if self.bar.value is None else f"{self.bar.value:.0f}% LEFT")
        # スタイルシートの文字色も現在のバーの色へ合わせる。
        color = self.bar.foreground_color()
        style = f"color: rgba({color.red()}, {color.green()}, {color.blue()}, {color.alpha()}); background: transparent;"
        if self.value_label.styleSheet() != style:
            self.value_label.setStyleSheet(style)
        stamp = window.get("resets_at") if isinstance(window, dict) else None
        set_text(self.reset_label, reset_text(stamp, self._zone, weekly=self._weekly))
