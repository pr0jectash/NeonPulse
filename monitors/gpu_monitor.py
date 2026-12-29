"""GPUの現在値を返すMonitor。描画やQtには依存しない。"""

import math
import time

from config.settings import GPU_INDEX, GPU_RETRY_SECONDS
from monitors.monitor_base import MonitorBase
from monitors.nvml_reader import NvmlError, NvmlReader


class GpuMonitor(MonitorBase):
    def __init__(self, index=GPU_INDEX, reader_factory=NvmlReader, clock=time.monotonic):
        """取得窓口と再接続時刻を保持する。初期化は最初のreadで行う。"""
        super().__init__()
        self._index, self._reader_factory, self._clock = index, reader_factory, clock
        self._reader, self._retry_at, self._name = None, 0.0, None

    @staticmethod
    def _number(value, maximum=None, allow_negative=False):
        """容量・使用率の負数やNaNをNoneにする。温度は負数も実測値として保持する。"""
        if value is None or not math.isfinite(value) or (value < 0 and not allow_negative):
            return None
        return min(value, maximum) if maximum is not None else value

    def read(self):
        """1秒周期で呼ばれる。ドライバー不在でもほかのパネルを止めずに欠測を返す。"""
        now = self._clock()
        data = {"name": self._name, "available": False, "usage": None, "temperature": None,
                "frequency_mhz": None, "vram_total_bytes": None, "vram_used_bytes": None, "vram_usage": None}
        if self._reader is None and now < self._retry_at:
            return data
        try:
            if self._reader is None:
                self._reader = self._reader_factory(self._index)
            raw = self._reader.read()
        except (OSError, AttributeError, NvmlError):
            self.close()
            self._retry_at = now + GPU_RETRY_SECONDS
            return data
        self._name = raw.get("name") or self._name
        data.update(name=self._name, available=True)
        for key in ("usage", "temperature", "frequency_mhz", "vram_total_bytes", "vram_used_bytes"):
            data[key] = self._number(raw.get(key), 100 if key == "usage" else None, key == "temperature")
        total, used = data["vram_total_bytes"], data["vram_used_bytes"]
        if total == 0:
            data["vram_total_bytes"] = None
        if total and used is not None:
            if used <= total:
                data["vram_usage"] = used / total * 100
            else:
                data["vram_used_bytes"] = None
        return data

    def close(self):
        """終了・切断時に取得窓口を閉じる。stop/startの一時停止とは分けて扱う。"""
        if self._reader is not None:
            self._reader.close()
            self._reader = None
