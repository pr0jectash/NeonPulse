import math

import psutil

from monitors.monitor_base import MonitorBase


class CpuMonitor(MonitorBase):
    def __init__(self):
        """共通の基準保存先と、起動時に一度だけ取得するCPU情報を用意する。"""
        super().__init__()
        # 起動時に1回だけ取得する情報
        self.info = {
            "name": self._get_cpu_name(),                       # CPU
            "physical_cores": psutil.cpu_count(logical=False),  # 物理コア数
            "logical_cores": psutil.cpu_count(logical=True),    # 論理CPU数
        }


    def read(self) -> dict:
        """累積CPU時間の差分から使用率を求め、クロック・温度・平均負荷と返す。"""
        per_cpu = self._get_usage()
        usage = sum(per_cpu) / len(per_cpu) if per_cpu else 0.0

        return {
            "usage": usage,                         # CPU全体の使用率
            "per_cpu": per_cpu,                     # 論理CPUごとの使用率
            "frequency_mhz": self._get_frequency(), # 現在のCPUクロック
            "temperature": self._get_temperature(), # cpu温度
            "load_average": self._get_load_average(), # 1分・5分・15分の平均負荷
        }

    def _get_usage(self) -> list[float]:
        """共通の基準更新処理を各論理CPUへ適用する。負になった時間差分は0とする。"""
        times = psutil.cpu_times(percpu=True)
        active_keys = set(range(len(times)))
        self.retain_baselines(active_keys)
        usages = []
        for index, item in enumerate(times):
            # Linuxのguest/guest_niceはuser/niceにも含まれるため、二重に加算しない。
            counters = {field: value for field, value in item._asdict().items()
                        if field not in ("guest", "guest_nice")}
            delta = self.counter_deltas(index, counters)
            total = sum(delta.values()) if delta else 0
            idle = delta.get("idle", 0) + delta.get("iowait", 0) if delta else 0
            usages.append(round(max(0, min(100, (total - idle) / total * 100)), 1) if total else 0.0)
        return usages

    def _get_load_average(self) -> tuple[float, float, float] | None:
        """実行可能・待機中タスクの平均数を返す。使用率の%とは異なる値。"""
        try:
            return tuple(psutil.getloadavg())
        except (AttributeError, OSError, NotImplementedError):
            return None

    def _get_cpu_name(self) -> str:
        """CPU名を取得する"""
        try:
            with open("/proc/cpuinfo", "r") as file:
                for line in file:
                    if line.startswith("model name"):
                        return line.split(":", 1)[1].strip()
        except OSError:
            pass

        return "Unknown CPU"

    def _get_frequency(self) -> float | None:
        """現在のCPUクロックをMHzで取得する"""
        frequency = psutil.cpu_freq()

        if frequency is None:
            return None

        return frequency.current

    def _get_temperature(self) -> float | None:
        """CPU温度を取得する。取得例外や欠測はNoneにし、次の周期で再取得する。"""
        try:
            temps = psutil.sensors_temperatures()
        except (AttributeError, OSError, NotImplementedError, TypeError, ValueError):
            # 現在温度だけでなく、psutil内のcritical等の欠測の変換でも例外が起こり得る。
            # 温度だけを欠測にして、CPU使用率や後続のMonitorの更新を続ける。
            return None

        if not isinstance(temps, dict):
            return None

        for sensor in temps.get("k10temp") or ():
            if getattr(sensor, "label", None) in ("Tctl", "Tdie"):
                value = getattr(sensor, "current", None)
                # 欠測した候補は読み飛ばし、もう一方の温度を探す。負の実測値は保持する。
                if (not isinstance(value, bool) and isinstance(value, (int, float))
                        and math.isfinite(value)):
                    return float(value)

        return None
