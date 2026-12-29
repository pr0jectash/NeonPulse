"""低頻度のCodex通信をGUIから分離する。センサー用Timerをそのまま使う。"""

import threading

from PySide6.QtCore import QObject, Signal


class ChatGptPoller(QObject):
    updated = Signal(dict)

    def __init__(self, monitor, parent=None):
        """Monitorとワーカーの参照を保持する。Timerや通信はここでは開始しない。"""
        super().__init__(parent)
        self.monitor = monitor
        self._thread = None
        self._stopped = False

    def start(self):
        """一時停止を解除する。取得間隔の判定は次のtickで行う。"""
        self.monitor.resume()
        self._stopped = False

    def tick(self):
        """必要なときだけ1つのスレッドで取得する。同時通信を増やさない。"""
        if self._stopped or (self._thread is not None and self._thread.is_alive()) or not self.monitor.poll_due():
            return
        self._thread = threading.Thread(target=self._refresh, name="neonpulse-codex-usage", daemon=True)
        self._thread.start()

    def _refresh(self):
        """バックグラウンドで取得し、QtのSignalでメインスレッドへ渡す。"""
        if self._stopped:
            return
        data = self.monitor.refresh()
        if not self._stopped:
            self.updated.emit(data)

    def stop(self):
        """終了・一時停止時に通信を中止する。子プロセスも残さない。"""
        self._stopped = True
        self.monitor.close()
        if self._thread is not None:
            self._thread.join(timeout=1)
