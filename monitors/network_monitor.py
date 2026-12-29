"""送受信バイト数の差分から速度を取得する。GUIや履歴の保存には依存しない。"""

import time

import psutil

from config.settings import NETWORK_INTERFACES
from monitors.monitor_base import MonitorBase


class NetworkMonitor(MonitorBase):
    def __init__(self, interfaces=NETWORK_INTERFACES, clock=None):
        """対象の設定と単調増加時計を用意する。初回のread()は基準作成だけ行う。"""
        super().__init__()
        self._interfaces = tuple(interfaces)
        self._clock = time.monotonic if clock is None else clock
        self._last_time = None

    def read(self) -> dict:
        """機器ごとの差分を経過秒数で割って合算する。初回・取得失敗は速度None。"""
        try:
            # psutil側の自動巻き戻り補正を無効にし、共通基底で基準を更新する。
            counters = psutil.net_io_counters(pernic=True, nowrap=False) or {}
        except OSError:
            self.reset_baselines()
            self._last_time = None
            return self._result(self._clock(), (), None, None)
        now = self._clock()
        elapsed = None if self._last_time is None else now - self._last_time
        if elapsed is not None and elapsed <= 0:
            # 同時刻の再取得でバイト差分を消費しない。次の正の測定区間まで基準を保つ。
            return self._result(now, tuple(sorted(self._baselines)), None, None)
        names = tuple(sorted(name for name in counters
                             if (name in self._interfaces if self._interfaces else name not in ("lo", "lo0"))))
        self.retain_baselines(set(names))
        self._last_time = now
        download = upload = 0.0
        has_measurement = False
        for name in names:
            item = counters[name]
            delta = self.counter_deltas(name, {"rx": item.bytes_recv, "tx": item.bytes_sent})
            if delta is not None and elapsed is not None:
                download += delta["rx"] / elapsed
                upload += delta["tx"] / elapsed
                has_measurement = True
        return self._result(now, names, download if has_measurement else None,
                            upload if has_measurement else None)

    @staticmethod
    def _result(timestamp, interfaces, download, upload):
        """配信する形を揃える。bpsはbytes per secondで、値をbitへ変換しない。"""
        return {"timestamp": timestamp, "interfaces": interfaces,
                "download_bps": download, "upload_bps": upload}
