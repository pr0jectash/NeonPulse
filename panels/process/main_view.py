"""Process一覧View。センサー取得を持たず、全行を1つの補間Timerで更新する。"""

import math

from PySide6.QtCore import QElapsedTimer, QEvent, Qt, QTimer
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from config.settings import ANIMATION_FPS, PROCESS_TRANSITION_MS
from config.theme import PROCESS_FONT_FAMILY, TEXT_SECONDARY
from panels.process.table_model import ProcessTableModel
from widgets.process.table import ProcessTable


class ProcessMainView(QWidget):
    def __init__(self):
        """表と補間用Timerを1つずつ作り、行数に関係なく同じ構成を保つ。"""
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        self.model = ProcessTableModel(self)
        self.table = ProcessTable()
        self.table.setModel(self.model)
        layout.addWidget(self.table, 1)
        self.status_label = QLabel("WAITING FOR PROCESSES")
        self.status_label.setStyleSheet(
            f'color: {TEXT_SECONDARY}; font: 9px "{PROCESS_FONT_FAMILY}"; background: transparent;')
        layout.addWidget(self.status_label)
        self._clock = QElapsedTimer()
        self._progress = 1.0
        self._timer = QTimer(self)
        self._timer.setInterval(max(1, round(1000 / max(1, ANIMATION_FPS))))
        self._timer.timeout.connect(self._advance)

    def update_data(self, data):
        """実測一覧を更新し、RAM順が変わっても閲覧中のプロセス位置をできるだけ保つ。"""
        scroll = self.table.verticalScrollBar()
        top_row = self.table.rowAt(0)
        anchor = self.model.rows[top_row]["identity"] if 0 <= top_row < len(self.model.rows) else None
        offset = self.table.rowViewportPosition(top_row) if top_row >= 0 else 0
        old_scroll = scroll.value()
        rows = data.get("processes", [])
        reset = self.model.set_snapshot(rows)
        if reset and old_scroll:
            new_row = next((index for index, row in enumerate(rows) if row["identity"] == anchor), None)
            if new_row is not None:
                self.table.scrollTo(self.model.index(new_row, 0), self.table.ScrollHint.PositionAtTop)
                scroll.setValue(scroll.value() - offset)
            else:
                scroll.setValue(old_scroll)
        self.status_label.setText(f"{len(rows)} PROCESSES  /  RAM ↓  /  CPU: WHOLE PC"
                                  if data.get("available", True) else "PROCESS DATA UNAVAILABLE")
        self._progress = 0.0
        self._sync_animation()

    def _sync_animation(self):
        """値が変化する間だけ設定FPSで動かす。最小化・非表示中は停止する。"""
        if self.isVisible() and not self.window().isMinimized() and self.model.is_changing():
            self._clock.start()
            self._timer.start()
        else:
            self._timer.stop()

    def _advance(self):
        """経過時間で補間値を更新し、見えている表の領域だけを再描画する。"""
        if not self.isVisible() or self.window().isMinimized():
            self._timer.stop()
            return
        self._progress = min(1, self._progress + self._clock.restart() / max(1, PROCESS_TRANSITION_MS))
        self.model.advance((1 - math.cos(math.pi * self._progress)) / 2)
        self.table.viewport().update()
        if self._progress >= 1 or not self.model.is_changing():
            self._timer.stop()

    def showEvent(self, event):
        """表示復帰時に必要な補間を再開し、親ウィンドウの状態変更を監視する。"""
        super().showEvent(event)
        self.window().installEventFilter(self)
        self._sync_animation()

    def hideEvent(self, event):
        """隠れた一覧の補間Timerを止める。"""
        self._timer.stop()
        super().hideEvent(event)

    def eventFilter(self, watched, event):
        """最小化・復帰時にアニメーションを停止・再開する。"""
        if watched == self.window() and event.type() == QEvent.Type.WindowStateChange:
            self._sync_animation()
        return super().eventFilter(watched, event)
