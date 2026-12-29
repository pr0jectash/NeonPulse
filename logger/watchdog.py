"""例外を伴わないGUI停止と、長時間動作中の状態を記録する。"""

import faulthandler
from datetime import datetime
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import threading
import time

from PySide6.QtCore import QObject, QTimer

from logger import LOG_BACKUP_COUNT, LOG_DIRECTORY, LOG_MAX_BYTES, _logger, _runtime_context


class GuiWatchdog(QObject):
    """GUIの応答を別スレッドとfaulthandlerのタイマーで監視する。"""

    def __init__(self, parent=None, *, log_directory=None, stall_seconds=30,
                 health_seconds=60, heartbeat_ms=1000, check_seconds=1):
        super().__init__(parent)
        self._directory = Path(log_directory) if log_directory is not None else LOG_DIRECTORY
        self._stall_seconds = stall_seconds
        self._health_seconds = health_seconds
        self._check_seconds = check_seconds
        self._last_heartbeat = time.monotonic()
        self._status = "starting"
        self._status_provider = None
        self._stop_event = threading.Event()
        self._thread = None
        self._fault_log = None
        self._timer = QTimer(self)
        self._timer.setInterval(heartbeat_ms)
        self._timer.timeout.connect(self._heartbeat)

    def set_status_provider(self, provider):
        """Qtの状態はGUI側だけで取得し、監視スレッドには文字列を渡す。"""
        self._status_provider = provider

    def start(self):
        """画面の構築前に開始すれば、初回センサー取得の停止も検出できる。"""
        if self._thread is not None:
            return
        self._last_heartbeat = time.monotonic()
        try:
            self._directory.mkdir(parents=True, exist_ok=True)
            self._fault_log = RotatingFileHandler(
                self._directory / "neonpulse-stacks.log", maxBytes=LOG_MAX_BYTES,
                backupCount=LOG_BACKUP_COUNT, encoding="utf-8",
            )
            self._rotate_fault_log()
            self._fault_log.stream.write(
                f"\nNative stacks: started={datetime.now().astimezone().isoformat(timespec='seconds')} "
                f"pid={os.getpid()} timeout={self._stall_seconds}s\n"
            )
            self._fault_log.stream.flush()
            faulthandler.enable(file=self._fault_log.stream, all_threads=True)
            self._arm_native_dump()
        except (OSError, RuntimeError):
            _logger.exception("Could not enable native stack capture")
            self._close_fault_log()
        self._timer.start()
        self._thread = threading.Thread(target=self._watch, name="neonpulse-watchdog", daemon=True)
        self._thread.start()
        _logger.info("GUI watchdog started: timeout=%ss health_interval=%ss stacks=%s",
                     self._stall_seconds, self._health_seconds,
                     self._fault_log.baseFilename if self._fault_log else "unavailable")

    def _rotate_fault_log(self):
        """C側の書き込みを停止している間だけファイルを切り替える。"""
        if os.fstat(self._fault_log.stream.fileno()).st_size >= LOG_MAX_BYTES:
            faulthandler.disable()
            self._fault_log.doRollover()
            faulthandler.enable(file=self._fault_log.stream, all_threads=True)

    def _arm_native_dump(self):
        # このタイマーはGILを取得できない状態でもPythonスタックを出力できる。
        # 1回だけ出力する。応答が戻るまで同じ停止でファイルを増やし続けない。
        faulthandler.dump_traceback_later(
            self._stall_seconds, repeat=False, file=self._fault_log.stream,
        )

    def _heartbeat(self):
        """イベントループが動いたことを通知し、停止検出の期限を更新する。"""
        self._last_heartbeat = time.monotonic()
        if self._status_provider is not None:
            self._status = self._status_provider()
        if self._fault_log is not None:
            try:
                faulthandler.cancel_dump_traceback_later()
                self._rotate_fault_log()
                self._arm_native_dump()
            except (OSError, RuntimeError):
                _logger.exception("Could not rearm native stack capture")
                self._close_fault_log()

    def _watch(self):
        """GUIが止まっても、GILを取得できれば経過時間とメモリを記録する。"""
        last_health = time.monotonic()
        stalled = False
        while not self._stop_event.wait(self._check_seconds):
            now = time.monotonic()
            age = now - self._last_heartbeat
            if age >= self._stall_seconds:
                if not stalled:
                    _logger.error("GUI unresponsive: heartbeat_age=%.1fs last_state=[%s] (%s)",
                                  age, self._status, _runtime_context())
                    stalled = True
            elif stalled:
                _logger.info("GUI recovered (%s)", _runtime_context())
                stalled = False
            if now - last_health >= self._health_seconds:
                _logger.info("Health: heartbeat_age=%.1fs last_state=[%s] (%s)",
                             age, self._status, _runtime_context())
                last_health = now

    def _close_fault_log(self):
        if self._fault_log is not None:
            # faulthandlerはファイル記述子を保持するため、closeより先に解除する。
            faulthandler.cancel_dump_traceback_later()
            faulthandler.disable()
            self._fault_log.close()
            self._fault_log = None

    def stop(self):
        """通常終了時には監視とC側のタイマーを解除し、終了を記録する。"""
        if self._thread is None or self._stop_event.is_set():
            return
        self._timer.stop()
        self._stop_event.set()
        self._thread.join(timeout=2)
        self._close_fault_log()
        _logger.info("Application stopped (%s)", _runtime_context())
