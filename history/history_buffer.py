"""GUIに依存しない短期履歴。時計が変更されても影響しない単調増加時刻を使う。"""

from collections import deque
from dataclasses import dataclass
import math
import time


@dataclass(frozen=True, slots=True)
class HistorySample:
    timestamp: float
    value: float | None


class HistoryBuffer:
    """指定した秒数のデータをメモリだけに保持する。Noneは取得できなかった区間。"""

    def __init__(self, duration_seconds=60, max_samples=600, clock=time.monotonic):
        """保持期間・最大件数・時計を用意する。時計の差し替えは検証にも使える。"""
        if duration_seconds <= 0 or max_samples <= 0:
            raise ValueError("履歴の秒数と最大件数は正数で指定してください")
        self.duration_seconds = duration_seconds
        self._clock = clock
        self._samples = deque(maxlen=max_samples)

    def append(self, value, timestamp=None):
        """値と時刻を1件保存し、60秒より古い値を捨てる。件数も上限で制限する。"""
        timestamp = self._clock() if timestamp is None else timestamp
        if not math.isfinite(timestamp):
            raise ValueError("時刻は有限の数値で指定してください")
        if self._samples and timestamp < self._samples[-1].timestamp:
            raise ValueError("時刻は古い順に追加してください")
        if value is not None and not math.isfinite(value):
            value = None
        self._samples.append(HistorySample(timestamp, value))
        self._prune(timestamp)

    def _prune(self, now):
        """保持期間を過ぎた値を先頭から除く。ちょうど60秒前の値までは残す。"""
        cutoff = now - self.duration_seconds
        while self._samples and self._samples[0].timestamp < cutoff:
            self._samples.popleft()

    def snapshot(self, now=None):
        """表示用の変更できないコピーを返す。取得が止まった後の古い値も除く。"""
        self._prune(self._clock() if now is None else now)
        return tuple(self._samples)

    def clear(self):
        """全件破棄する。ディスクには何も書かない。"""
        self._samples.clear()
