"""Codexの小型画面。残量2組と、サイズが変わらない取得状態の欄を配置する。"""

from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from config import settings
from config.theme import (CODEX_CAPTION_FONT_PIXELS, CODEX_TITLE_FONT_PIXELS, CODEX_FIVE_HOUR_COLOR,
                          CODEX_WEEKLY_COLOR, CYAN, ORANGE, TEXT_SECONDARY)
from widgets.codex.quota_window import QuotaWindow, quota_label, set_text


class CodexMainView(QWidget):
    def __init__(self):
        """専用バー2つと常設の状態欄を作る。取得やポーリングTimerは持たない。"""
        super().__init__()
        try:
            self._zone = ZoneInfo(settings.CHAT_GPT_DISPLAY_TIMEZONE)
        except ZoneInfoNotFoundError:
            self._zone = timezone.utc
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        header = QHBoxLayout()
        self.title_label = quota_label("CODEX", CODEX_TITLE_FONT_PIXELS, CODEX_WEEKLY_COLOR)
        self.status_label = quota_label("● CONNECTING", CODEX_CAPTION_FONT_PIXELS)
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        header.addWidget(self.title_label, 1)
        header.addWidget(self.status_label, 1)
        layout.addLayout(header)
        self.five_hour = QuotaWindow("5H WINDOW", CODEX_FIVE_HOUR_COLOR, self._zone)
        self.weekly = QuotaWindow("WEEKLY", CODEX_WEEKLY_COLOR, self._zone, weekly=True)
        layout.addWidget(self.five_hour, 1)
        layout.addWidget(self.weekly, 1)
        self.footer = QWidget()
        self.footer.setFixedHeight(38)
        footer = QVBoxLayout(self.footer)
        footer.setContentsMargins(0, 0, 0, 0)
        footer.setSpacing(1)
        self.notice_label = quota_label("ESTABLISHING UPLINK", CODEX_CAPTION_FONT_PIXELS)
        self.detail_label = quota_label("AWAITING ACCOUNT DATA", CODEX_CAPTION_FONT_PIXELS)
        self.sync_label = quota_label("LAST SYNC —", 9)
        for label in (self.notice_label, self.detail_label, self.sync_label):
            footer.addWidget(label)
        layout.addWidget(self.footer)

    def update_data(self, data):
        """実際の連続失敗数で注意表示を切り替え、成功したら自動で通常表示に戻す。"""
        status = data.get("status", "NOT_FETCHED")
        failures = data.get("consecutive_failures", 0)
        threshold = data.get("failure_threshold", settings.CHAT_GPT_FAILURE_THRESHOLD)
        caution = bool(data.get("maintenance_required")) or failures >= threshold
        healthy = status == "ONLINE" and not data.get("stale", False)
        self.five_hour.set_window(data.get("five_hour"), muted=not healthy)
        self.weekly.set_window(data.get("weekly"), muted=not healthy)
        if caution:
            state, notice, detail, color = "CAUTION", "CAUTION // FETCH ERROR", "MAINTENANCE REQUIRED", ORANGE
        elif failures:
            state, notice, detail, color = "RETRYING", f"UPLINK RETRY // {failures} OF {threshold}", "LAST KNOWN VALUES", ORANGE
            if status == "AUTH_REQUIRED":
                detail = "SIGN IN TO CODEX"
            elif status == "CLI_NOT_FOUND":
                detail = "CODEX NOT FOUND"
        elif status == "DISABLED":
            state, notice, detail, color = "OFFLINE", "MONITOR DISABLED", "ACCOUNT LINK PAUSED", TEXT_SECONDARY
        elif status == "STALE" or data.get("stale", False):
            state, notice, detail, color = "DELAYED", "SYNC DELAYED", "LAST KNOWN VALUES", ORANGE
        elif healthy:
            state, notice, detail, color = "ONLINE", "ACCOUNT SYNCED", "REMAINING ALLOWANCE", CYAN
            if data.get("five_hour") is None or data.get("weekly") is None:
                detail = "SOME LIMIT DATA UNAVAILABLE"
        else:
            state, notice, detail, color = "CONNECTING", "ESTABLISHING UPLINK", "AWAITING ACCOUNT DATA", TEXT_SECONDARY
        for label, text in ((self.status_label, "● " + state), (self.notice_label, notice), (self.detail_label, detail)):
            set_text(label, text)
        for label in (self.status_label, self.notice_label):
            style = f"color: {color}; background: transparent;"
            if label.styleSheet() != style:
                label.setStyleSheet(style)
        updated = data.get("updated_at")
        stamp = "—"
        if updated is not None:
            try:
                stamp = datetime.fromtimestamp(updated, self._zone).strftime("%H:%M %Z")
            except (ValueError, OSError, OverflowError, TypeError):
                pass
        set_text(self.sync_label, "LAST SYNC " + stamp)
