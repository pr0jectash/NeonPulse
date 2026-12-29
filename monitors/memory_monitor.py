"""RAMとSwapの実測値。RAM容量を分母に、Swap込みの使用率を計算する。"""

import math

import psutil

from monitors.monitor_base import MonitorBase


class MemoryMonitor(MonitorBase):
    def _read_ram(self):
        """RAM総容量と使用量を返す。使用量はtotal-availableで、回収可能なキャッシュを除く。"""
        try:
            memory = psutil.virtual_memory()
            total, available = memory.total, memory.available
            if not math.isfinite(total) or total <= 0 or not math.isfinite(available):
                return None, None
            return total, total - max(0, min(total, available))
        except (OSError, NotImplementedError):
            return None, None

    def _read_swap(self):
        """Swapの総容量・使用量を返す。Swap無効は0、取得失敗はNoneとして区別する。"""
        try:
            swap = psutil.swap_memory()
            total, used = swap.total, swap.used
            if not math.isfinite(total) or not math.isfinite(used) or total < 0 or used < 0 or used > total:
                return None, None
            return total, used
        except (OSError, NotImplementedError):
            return None, None

    def read(self):
        """瞬間の容量を取得する。使用率の数値は100%で切らず、描画側がゲージだけ制限する。"""
        ram_total, ram_used = self._read_ram()
        swap_total, swap_used = self._read_swap()
        combined = ram_used + swap_used if ram_used is not None and swap_used is not None else None
        return {"ram_total_bytes": ram_total, "ram_used_bytes": ram_used,
                "swap_total_bytes": swap_total, "swap_used_bytes": swap_used,
                "combined_used_bytes": combined,
                "usage": combined / ram_total * 100 if combined is not None and ram_total else None}
