"""Storage下段。複数の幾何学メーターを1つのアニメーションTimerで管理する。"""

import math

from PySide6.QtCore import QElapsedTimer, QEvent, Qt, QTimer
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QFrame, QGridLayout, QScrollArea, QVBoxLayout, QWidget

from config.settings import ANIMATION_FPS, STORAGE_TRANSITION_MS
from config.theme import BACKGROUND_COLOR
from widgets.storage.drive_gauge import StorageDriveGauge


class StorageDevicesView(QWidget):
    def __init__(self):
        """機器用のグリッドと共通Timerを作る。機器が多い場合は縦スクロールする。"""
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet("QScrollArea {background: transparent;} QScrollBar:vertical {width: 7px;}")
        self.content = QWidget()
        # ScrollAreaの既定の白い背景を消す。単体で表示してもネオンが暗い背景へ広がる。
        palette = self.scroll.palette()
        palette.setColor(QPalette.ColorRole.Window, QColor(BACKGROUND_COLOR))
        palette.setColor(QPalette.ColorRole.Base, QColor(BACKGROUND_COLOR))
        self.scroll.setPalette(palette)
        self.scroll.viewport().setPalette(palette)
        self.content.setPalette(palette)
        self.content.setAutoFillBackground(True)
        self.grid = QGridLayout(self.content)
        self.grid.setContentsMargins(0, 6, 0, 0)
        self.grid.setHorizontalSpacing(0)
        self.grid.setVerticalSpacing(8)
        self.scroll.setWidget(self.content)
        layout.addWidget(self.scroll)
        self.gauges = {}
        self._keys = None
        self._progress = 1.0
        self._clock = QElapsedTimer()
        self._timer = QTimer(self)
        self._timer.setInterval(max(1, round(1000 / max(1, ANIMATION_FPS))))
        self._timer.timeout.connect(self._advance)
        self.update_data({"devices": []})

    def update_data(self, data):
        """実在する各機器を種類順に並べ、容量と色の補間目標を更新する。"""
        rows = data.get("devices", [])
        groups = [[row for row in rows if row["kind"] == kind] or [{"kind": kind}]
                  for kind in ("M.2", "SSD", "HDD")]
        keys = tuple((row.get("name", "empty-" + row["kind"]), row["kind"]) for group in groups for row in group)
        if keys != self._keys:
            while self.grid.count():
                widget = self.grid.takeAt(0).widget()
                widget.hide()
                widget.deleteLater()
            self.gauges = {}
            for column, group in enumerate(groups):
                self.grid.setColumnStretch(column, 1)
                for index, row in enumerate(group):
                    key = row.get("name", "empty-" + row["kind"])
                    gauge = StorageDriveGauge(row["kind"])
                    self.gauges[key] = gauge
                    self.grid.addWidget(gauge, index, column, Qt.AlignmentFlag.AlignTop)
            self._keys = keys
        for group in groups:
            for row in group:
                self.gauges[row.get("name", "empty-" + row["kind"])].set_data(row)
        self._progress = 0.0
        self._sync_animation()

    def _changing(self):
        """1台でも表示値に差があれば、全機器共通のTimerを動かす。"""
        return any(gauge.geometry_widget.is_changing() for gauge in self.gauges.values())

    def _sync_animation(self):
        """表示中で値に差があるときだけ補間する。非表示・最小化・静止中は停止。"""
        if self.isVisible() and not self.window().isMinimized() and self._changing():
            self._clock.start()
            self._timer.start()
        else:
            self._timer.stop()

    def _advance(self):
        """実際の経過時間で進み具合を決め、FPSに沿って全機器をまとめて描画する。"""
        if not self.isVisible() or self.window().isMinimized():
            self._timer.stop()
            return
        self._progress = min(1, self._progress + self._clock.restart() / max(1, STORAGE_TRANSITION_MS))
        blend = (1 - math.cos(math.pi * self._progress)) / 2
        for gauge in self.gauges.values():
            if gauge.geometry_widget.is_changing():
                gauge.geometry_widget.advance(blend)
        if self._progress >= 1 or not self._changing():
            self._timer.stop()

    def showEvent(self, event):
        """再表示時に補間を再開し、親ウィンドウの最小化・復帰も監視する。"""
        super().showEvent(event)
        self.window().installEventFilter(self)
        self._sync_animation()

    def hideEvent(self, event):
        """非表示になったら全機器のアニメーションを停止する。"""
        self._timer.stop()
        super().hideEvent(event)

    def eventFilter(self, watched, event):
        """ウィンドウ復帰時は残りの補間を再開し、最小化時は止める。"""
        if watched == self.window() and event.type() == QEvent.Type.WindowStateChange:
            self._sync_animation()
        return super().eventFilter(watched, event)
