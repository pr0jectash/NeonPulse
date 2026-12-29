"""プロセスごとの累積CPU時間とRSSを測る。表示用Qt部品に依存しない。"""

import time

import psutil

from config.settings import PROCESS_COMMAND_CACHE_SECONDS
from monitors.monitor_base import MonitorBase
from utils.process_name import process_display_name


class ProcessMonitor(MonitorBase):
    def __init__(self, clock=None):
        """PIDと起動時刻を組にして基準を持ち、PID再利用による速度の跳ね上がりを防ぐ。"""
        super().__init__()
        self._clock = time.monotonic if clock is None else clock
        self._last_time = None
        self._logical_cpus = psutil.cpu_count(logical=True) or 1
        self._commands = {}

    def _name(self, process, info, identity, now):
        """コマンド名の短期キャッシュを使う。権限不足・終了時はOSの名前へ戻す。"""
        cached = self._commands.get(identity)
        if cached is not None and now - cached[0] < PROCESS_COMMAND_CACHE_SECONDS:
            return cached[1]
        try:
            cmdline = process.cmdline()
        except (psutil.Error, OSError):
            cmdline = []
        name = process_display_name(cmdline, info.get("name") or "PROCESS")
        if identity[1] is not None:
            self._commands[identity] = (now, name)
        return name

    def read(self):
        """全プロセスを一度走査し、RAM量の降順で返す。CPUはPC全体を100%とする。"""
        now = self._clock()
        elapsed = None if self._last_time is None else now - self._last_time
        advance = elapsed is None or elapsed > 0
        try:
            ram_total = psutil.virtual_memory().total
        except OSError:
            ram_total = None
        rows, live, measured = [], set(), set()
        available = True
        try:
            for process in psutil.process_iter(
                    attrs=["pid", "name", "create_time", "cpu_times", "memory_info", "status"], ad_value=None):
                try:
                    # process_iterのキャッシュ内でPIDが再利用された場合も、古い起動時刻を使わない。
                    if not process.is_running():
                        continue
                    info = process.info
                    if info.get("status") in (psutil.STATUS_ZOMBIE, psutil.STATUS_DEAD):
                        continue
                    pid = info["pid"]
                    identity = (pid, info.get("create_time"))
                    live.add(identity)
                    times, memory = info.get("cpu_times"), info.get("memory_info")
                    cpu = None
                    if times is not None and identity[1] is not None:
                        measured.add(identity)
                        if advance:
                            delta = self.counter_deltas(identity, {"user": times.user, "system": times.system})
                            if delta is not None and elapsed is not None:
                                cpu = max(0, min(100, sum(delta.values()) / elapsed / self._logical_cpus * 100))
                    rss = max(0, memory.rss) if memory is not None else None
                    ram = rss / ram_total * 100 if rss is not None and ram_total else None
                    rows.append({"pid": pid, "identity": identity, **self._name(process, info, identity, now),
                                 "cpu_percent": cpu, "ram_percent": ram, "ram_bytes": rss,
                                 "status": "ONLINE"})
                except (psutil.Error, OSError):
                    # 走査中に終了したプロセスは一覧へ追加せず、次のプロセスを続ける。
                    continue
        except (psutil.Error, OSError):
            available = False
        self.retain_baselines(measured)
        self._commands = {key: value for key, value in self._commands.items() if key in live}
        if advance:
            self._last_time = now
        rows.sort(key=lambda row: (-(row["ram_bytes"] if row["ram_bytes"] is not None else -1), row["pid"]))
        return {"timestamp": now, "processes": rows, "ram_total_bytes": ram_total, "available": available}
