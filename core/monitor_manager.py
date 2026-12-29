from PySide6.QtCore import QObject, QTimer, Signal, Slot

import time

from config.settings import HISTORY_SECONDS, SENSOR_INTERVAL_MS
from history.history_buffer import HistoryBuffer
from monitors.cpu_monitor import CpuMonitor
from monitors.network_monitor import NetworkMonitor
from monitors.system_monitor import SystemMonitor
from monitors.storage_monitor import StorageMonitor
from monitors.process_monitor import ProcessMonitor
from monitors.memory_monitor import MemoryMonitor
from monitors.gpu_monitor import GpuMonitor
from monitors.chat_gpt_monitor import ChatGptMonitor
from core.chat_gpt_poller import ChatGptPoller

class MonitorManager(QObject):
    """
    各Monitorのデータ取得を一括管理するクラス。

    QObjectを継承することで、QtのSignalを使用できる。
    """

    # CPUデータ取得後に発行する通知。
    # dict型のデータを受け渡す。
    cpu_updated = Signal(dict)
    system_updated = Signal(dict)
    network_updated = Signal(dict)
    storage_updated = Signal(dict)
    process_updated = Signal(dict)
    memory_updated = Signal(dict)
    gpu_updated = Signal(dict)
    chat_gpt_updated = Signal(dict)

    def __init__(self):
        super().__init__()

        # 各モニターのオブジェクト生成
        self.cpu_monitor = CpuMonitor()
        self.system_monitor = SystemMonitor()
        self.network_monitor = NetworkMonitor()
        self.storage_monitor = StorageMonitor()
        self.process_monitor = ProcessMonitor()
        self.memory_monitor = MemoryMonitor()
        self.gpu_monitor = GpuMonitor()
        self.chat_gpt_monitor = ChatGptMonitor()
        self.chat_gpt_poller = ChatGptPoller(self.chat_gpt_monitor, self)
        self.chat_gpt_poller.updated.connect(self._chat_gpt_received)
        self.gpu_history = HistoryBuffer(duration_seconds=HISTORY_SECONDS)
        self.cpu_history = HistoryBuffer(duration_seconds=HISTORY_SECONDS)
        self.download_history = HistoryBuffer(duration_seconds=HISTORY_SECONDS)
        self.upload_history = HistoryBuffer(duration_seconds=HISTORY_SECONDS)

        # 全Monitor共通のタイマー
        self.timer = QTimer(self)

        # タイマー発火時にupdate_all()を呼ぶ
        self.timer.timeout.connect(self.update_all)

    def start(self):
        """定期取得を開始する"""

        self.timer.start(SENSOR_INTERVAL_MS)
        self.chat_gpt_poller.start()

        # 初回取得
        self.update_all()

    def stop(self):
        """定期取得を停止する"""

        self.timer.stop()
        self.chat_gpt_poller.stop()
        # 監視状態はセンサー値ではないため、Timerを管理するCoreが決める。
        self.system_updated.emit({"status": "PAUSED"})

    def update_all(self):
        """
        登録されているMonitorからデータを取得し、
        Signalで配信する。
        """

        # CPU情報取得
        cpu_data = self.cpu_monitor.read()

        # センサーの取得周期だけで履歴を保存する。描画用の補間値は履歴に入れない。
        timestamp = time.monotonic()
        self.cpu_history.append(cpu_data.get("usage"), timestamp)
        cpu_data["timestamp"] = timestamp
        cpu_data["usage_history"] = self.cpu_history.snapshot(timestamp)

        # CPU情報を必要なPanelへ通知する
        self.cpu_updated.emit(cpu_data)

        # CPUと同じTimerでSystemも更新し、表示用Timerを増やさない。
        system_data = self.system_monitor.read()
        system_data["status"] = "ONLINE" if self.timer.isActive() else "PAUSED"
        self.system_updated.emit(system_data)

        # Networkも共通の1秒Timerで測る。送信と受信は同じ取得時刻で履歴へ記録する。
        network_data = self.network_monitor.read()
        timestamp = network_data["timestamp"]
        self.download_history.append(network_data.get("download_bps"), timestamp)
        self.upload_history.append(network_data.get("upload_bps"), timestamp)
        network_data["download_history"] = self.download_history.snapshot(timestamp)
        network_data["upload_history"] = self.upload_history.snapshot(timestamp)
        self.network_updated.emit(network_data)

        # Storageの容量とI/Oも同じセンサーTimerで取得し、表示へ配布する。
        self.storage_updated.emit(self.storage_monitor.read())

        # 一覧の取得も共通のセンサーTimerに集約する。横棒の補間はViewが担当する。
        self.process_updated.emit(self.process_monitor.read())

        # RAMとSwapも共通のセンサーTimerで取得する。100%を超える使用率もそのまま配信。
        self.memory_updated.emit(self.memory_monitor.read())

        # GPUの履歴も実測値だけ保存する。欠測はNoneのまま記録し、線をつながない。
        gpu_data = self.gpu_monitor.read()
        timestamp = time.monotonic()
        self.gpu_history.append(gpu_data.get("usage"), timestamp)
        gpu_data["timestamp"] = timestamp
        gpu_data["usage_history"] = self.gpu_history.snapshot(timestamp)
        self.gpu_updated.emit(gpu_data)

        # 通信は設定間隔でバックグラウンド取得。ここはキャッシュの配信だけ。
        self.chat_gpt_updated.emit(self.chat_gpt_monitor.read())
        if self.timer.isActive():
            self.chat_gpt_poller.tick()

    def close(self):
        """アプリ終了時の処理。一時停止と異なり、NVMLのハンドルも解放する。"""
        self.stop()
        self.gpu_monitor.close()

    @Slot(dict)
    def _chat_gpt_received(self, data):
        """ワーカーの結果をGUIスレッドで配信する。一時停止後の遅延通知は捨てる。"""
        if self.timer.isActive():
            self.chat_gpt_updated.emit(data)
