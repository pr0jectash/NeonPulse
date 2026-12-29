"""物理ディスクの容量と速度。GUIに依存せず、MonitorBaseの基準更新を共用する。"""

import json
import subprocess
import time

import psutil

from config.settings import STORAGE_DISCOVERY_SECONDS, STORAGE_KIND_OVERRIDES
from monitors.monitor_base import MonitorBase


class StorageMonitor(MonitorBase):
    def __init__(self, clock=None):
        """機器一覧と前回の取得時刻を保持する。機器一覧の取得はread()時に行う。"""
        super().__init__()
        self._clock = time.monotonic if clock is None else clock
        self._devices = []
        self._discovered_at = None
        self._last_time = None

    def _discover(self):
        """lsblkの親子構造から物理機器とマウント済みのファイルシステムを対応付ける。"""
        result = subprocess.run(
            ["lsblk", "--json", "--tree", "--exclude", "7", "--output",
             "KNAME,TYPE,ROTA,TRAN,MAJ:MIN,MOUNTPOINTS,MODEL"],
            capture_output=True, text=True, check=True, timeout=1,
        )
        devices = []
        owners = {}

        def collect(node, filesystems, owner):
            """子パーティション・暗号化領域を辿る。同じ領域のbind mountは1件にまとめる。"""
            mounts = tuple(path for path in node.get("mountpoints", ()) if path and path.startswith("/"))
            if mounts:
                key = node["maj:min"]
                filesystems[key] = mounts
                owners.setdefault(key, set()).add(owner)
            for child in node.get("children", ()):
                collect(child, filesystems, owner)

        for node in json.loads(result.stdout)["blockdevices"]:
            if node.get("type") != "disk":
                continue
            name = node["kname"]
            kind = STORAGE_KIND_OVERRIDES.get(name)
            if kind not in ("M.2", "SSD", "HDD"):
                kind = "M.2" if node.get("tran") == "nvme" else "HDD" if node.get("rota") else "SSD"
            filesystems = {}
            collect(node, filesystems, name)
            devices.append({"name": name, "kind": kind, "model": node.get("model") or name,
                            "identity": (name, node["maj:min"], node.get("model")),
                            "filesystems": filesystems})
        # 複数ディスクにまたがるRAID/LVMの容量を各ディスクへ二重計上しない。
        for device in devices:
            device["shared_capacity"] = any(len(owners[key]) > 1 for key in device["filesystems"])
        return sorted(devices, key=lambda item: (("M.2", "SSD", "HDD").index(item["kind"]), item["name"]))

    def _capacity(self, device):
        """マウント済み領域のused/totalを合算する。未マウント・取得失敗はNone。"""
        if not device["filesystems"] or device["shared_capacity"]:
            return None, None, None
        total = used = 0
        for mounts in device["filesystems"].values():
            usage = None
            for mount in mounts:
                try:
                    usage = psutil.disk_usage(mount)
                    break
                except OSError:
                    continue
            if usage is None:
                return None, None, None
            total += usage.total
            used += usage.used
        return used, total, max(0, min(100, used / total * 100)) if total else None

    def read(self):
        """1回のディスクI/O取得で機器別の速度を計算し、容量・合計速度と返す。"""
        now = self._clock()
        if self._discovered_at is None or now - self._discovered_at >= STORAGE_DISCOVERY_SECONDS:
            try:
                self._devices = self._discover()
            except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
                # 一時的な構成取得失敗では一覧を保持する。I/Oの欠測は別に扱う。
                pass
            self._discovered_at = now
        try:
            counters = psutil.disk_io_counters(perdisk=True, nowrap=False) or {}
        except OSError:
            counters = {}
        elapsed = None if self._last_time is None else now - self._last_time
        advance = elapsed is None or elapsed > 0
        self.retain_baselines({device["identity"] for device in self._devices if device["name"] in counters})
        rows = []
        for device in self._devices:
            read = write = None
            item = counters.get(device["name"])
            if item is not None and advance:
                delta = self.counter_deltas(device["identity"], {"read": item.read_bytes, "write": item.write_bytes})
                if delta is not None and elapsed is not None:
                    read, write = delta["read"] / elapsed, delta["write"] / elapsed
            used, total, usage = self._capacity(device)
            rows.append({"name": device["name"], "kind": device["kind"], "model": device["model"],
                         "used_bytes": used, "total_bytes": total, "usage": usage,
                         "read_bps": read, "write_bps": write,
                         "mountpoints": tuple(path for mounts in device["filesystems"].values() for path in mounts)})
        if advance:
            self._last_time = now
        # 合計は物理機器だけ。パーティションのI/Oを重ねて加算しない。
        def aggregate(field):
            """対象機器すべてが測定できた区間だけ、合計速度を返す。"""
            return sum(row[field] for row in rows) if rows and all(row[field] is not None for row in rows) else None
        return {"timestamp": now, "devices": rows,
                "read_bps": aggregate("read_bps"), "write_bps": aggregate("write_bps")}
