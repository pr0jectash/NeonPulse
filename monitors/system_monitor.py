"""日付・時刻・PCの稼働時間を取得する。Qtや画面部品には依存しない。"""

from datetime import datetime
import time

import psutil


class SystemMonitor:
    def __init__(self):
        """/procが使えない場合に備え、起動時刻を一度だけ取得しておく。"""
        try:
            self._boot_time = psutil.boot_time()
        except OSError:
            self._boot_time = None

    def read(self) -> dict:
        """OSのローカル時刻と起動からの秒数を返す。表示文字列には整形しない。"""
        return {
            "current_time": datetime.now().astimezone(),
            "uptime_seconds": self._get_uptime(),
        }

    def _get_uptime(self) -> float | None:
        """Linuxでは/proc/uptimeを使い、時刻の手動変更に影響されない稼働時間を得る。"""
        try:
            with open("/proc/uptime", encoding="ascii") as file:
                return max(0.0, float(file.read().split()[0]))
        except (OSError, ValueError, IndexError):
            if self._boot_time is None:
                return None
            return max(0.0, time.time() - self._boot_time)
