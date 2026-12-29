"""Codexの利用枠をメモリに保存するMonitor。readは通信せず即座に返す。"""

from copy import deepcopy
import math
import threading
import time

from config import settings
from monitors.codex_usage_reader import CodexUsageError, CodexUsageReader
from monitors.monitor_base import MonitorBase


def _window(raw):
    """利用枠を検証する。欠測を0%や無制限へ置き換えない。"""
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise CodexUsageError("UNSUPPORTED_SCHEMA")
    used = raw.get("usedPercent")
    if (isinstance(used, bool) or not isinstance(used, (int, float)) or
            used < 0 or used > 2147483647 or not math.isfinite(used)):
        raise CodexUsageError("UNSUPPORTED_SCHEMA")
    duration, reset = raw.get("windowDurationMins"), raw.get("resetsAt")
    for value, minimum in ((duration, 1), (reset, 0)):
        if value is not None and (type(value) is not int or value < minimum or value > 2**63 - 1):
            raise CodexUsageError("UNSUPPORTED_SCHEMA")
    return {"used_percent": used, "remaining_percent": max(0, 100 - used),
            "duration_minutes": duration, "resets_at": reset}


def normalize_limits(result, limit_id="codex"):
    """新旧の応答形式を扱い、primary/secondaryの順に依存せず期間で識別する。"""
    if not isinstance(result, dict):
        raise CodexUsageError("UNSUPPORTED_SCHEMA")
    mapping = result.get("rateLimitsByLimitId")
    if mapping is not None and not isinstance(mapping, dict):
        raise CodexUsageError("UNSUPPORTED_SCHEMA")
    if not mapping:
        legacy = result.get("rateLimits")
        if not isinstance(legacy, dict):
            raise CodexUsageError("UNSUPPORTED_SCHEMA")
        key = legacy.get("limitId") or "codex"
        if not isinstance(key, str):
            raise CodexUsageError("UNSUPPORTED_SCHEMA")
        mapping = {key: legacy}
    limits = {}
    for key, raw in mapping.items():
        if not isinstance(key, str) or not isinstance(raw, dict):
            raise CodexUsageError("UNSUPPORTED_SCHEMA")
        if any(raw.get(field) is not None and not isinstance(raw[field], str)
               for field in ("limitName", "planType", "limitId")):
            raise CodexUsageError("UNSUPPORTED_SCHEMA")
        # 少なくとも片方のキーが存在することを確認し、全項目の改名を検出する。
        if "primary" not in raw and "secondary" not in raw:
            raise CodexUsageError("UNSUPPORTED_SCHEMA")
        windows = [item for item in (_window(raw.get("primary")), _window(raw.get("secondary"))) if item is not None]
        limits[key] = {"name": raw.get("limitName"), "plan_type": raw.get("planType"), "windows": windows,
                       "five_hour": next((item for item in windows if item["duration_minutes"] == 300), None),
                       "weekly": next((item for item in windows if item["duration_minutes"] == 10080), None)}
    selected = limits.get(limit_id)
    return {"limit_id": limit_id, "limits_by_id": limits,
            "five_hour": selected["five_hour"] if selected else None,
            "weekly": selected["weekly"] if selected else None,
            "selected_limit_available": selected is not None}


class ChatGptMonitor(MonitorBase):
    def __init__(self, reader=None, *, enabled=None, poll_seconds=None, timeout_seconds=None,
                 stale_seconds=None, retry_seconds=None, max_retry_seconds=None, limit_id=None, failure_threshold=None,
                 clock=time.monotonic, wall_clock=time.time):
        """通信間隔・キャッシュ・再試行状態を用意する。生成時には通信しない。"""
        super().__init__()
        self.enabled = settings.CHAT_GPT_ENABLED if enabled is None else enabled
        self.poll_seconds = max(1, settings.CHAT_GPT_POLL_SECONDS if poll_seconds is None else poll_seconds)
        self.stale_seconds = max(1, settings.CHAT_GPT_STALE_SECONDS if stale_seconds is None else stale_seconds)
        self.retry_seconds = max(1, settings.CHAT_GPT_RETRY_SECONDS if retry_seconds is None else retry_seconds)
        self.max_retry_seconds = max(self.retry_seconds, settings.CHAT_GPT_MAX_RETRY_SECONDS
                                     if max_retry_seconds is None else max_retry_seconds)
        self.limit_id = settings.CHAT_GPT_LIMIT_ID if limit_id is None else limit_id
        self.failure_threshold = max(1, settings.CHAT_GPT_FAILURE_THRESHOLD
                                      if failure_threshold is None else failure_threshold)
        self.reader = reader or CodexUsageReader(settings.CHAT_GPT_CODEX_EXECUTABLE,
                        settings.CHAT_GPT_TIMEOUT_SECONDS if timeout_seconds is None else timeout_seconds)
        self._clock, self._wall_clock = clock, wall_clock
        self._lock = threading.Lock()
        self._data = None
        self._identity = None
        self._updated_at = self._updated_mono = None
        self._status = "NOT_FETCHED" if self.enabled else "DISABLED"
        self._next_poll = 0
        self._failures = 0
        self._seen_resets = set()

    def _expired_resets(self):
        """通過したリセットを返す。古い応答が続いても毎秒再取得しない。"""
        if self._data is None:
            return set()
        now = self._wall_clock()
        return {(key, item["duration_minutes"], item["resets_at"])
                for key, bucket in self._data["limits_by_id"].items() for item in bucket["windows"]
                if item["resets_at"] is not None and item["resets_at"] <= now}

    def poll_due(self):
        """Coreから呼ぶ時刻判定。失敗中はリセット時刻より再試行待ちを優先する。"""
        with self._lock:
            return self.enabled and (self._clock() >= self._next_poll or
                (self._status == "ONLINE" and bool(self._expired_resets() - self._seen_resets)))

    def refresh(self):
        """ワーカースレッドで通信する。成功時に全体を置き換え、失敗時は旧値を残す。"""
        if not self.enabled:
            return self.read()
        with self._lock:
            self._seen_resets.update(self._expired_resets())
        try:
            raw, identity = self.reader.read()
            data = normalize_limits(raw, self.limit_id)
        except CodexUsageError as error:
            if error.status == "CANCELLED":
                return self.read()
            with self._lock:
                self._status = error.status
                self._failures += 1
                delay = max(self.poll_seconds, min(self.max_retry_seconds,
                            self.retry_seconds * 2 ** min(self._failures - 1, 16)))
                self._next_poll = self._clock() + delay
                # ログイン切れのとき、別アカウントへ旧アカウントの残量を持ち越さない。
                if error.status in ("AUTH_REQUIRED", "UNSUPPORTED_AUTH"):
                    self._data = None
                    self._identity = None
                    self._updated_at = self._updated_mono = None
            return self.read()
        with self._lock:
            if identity != self._identity:
                self._seen_resets.clear()
            self._identity = identity
            self._data = data
            self._updated_at, self._updated_mono = self._wall_clock(), self._clock()
            self._status, self._failures = "ONLINE", 0
            self._next_poll = self._updated_mono + self.poll_seconds
            # 新しい応答のリセットは、すでに過ぎていても次の定期取得まで待つ。
            self._seen_resets = self._expired_resets()
        return self.read()

    def read(self):
        """メモリ上の最新値と鮮度を返す。残り時間も手元で計算し、通信しない。"""
        with self._lock:
            age = None if self._updated_mono is None else max(0, self._clock() - self._updated_mono)
            stale = age is not None and age >= self.stale_seconds
            data = deepcopy(self._data) if self._data is not None else {
                "limit_id": self.limit_id, "limits_by_id": {}, "five_hour": None, "weekly": None,
                "selected_limit_available": False,
            }
            data.update(status="STALE" if stale and self._status == "ONLINE" else self._status,
                        available=self._data is not None and self._status == "ONLINE" and not stale,
                        stale=stale, updated_at=self._updated_at, age_seconds=age,
                        codex_version=self.reader.version, consecutive_failures=self._failures,
                        failure_threshold=self.failure_threshold,
                        maintenance_required=self._failures >= self.failure_threshold)
        now = self._wall_clock()
        for bucket in data["limits_by_id"].values():
            for item in bucket["windows"]:
                item["reset_in_seconds"] = None if item["resets_at"] is None else max(0, item["resets_at"] - now)
        return data

    def close(self):
        """通信中の取得を中止し、Codex子プロセスを解放する。キャッシュはメモリに残す。"""
        self.reader.close()

    def resume(self):
        """一時停止中に閉じた通信を、次の取得周期で再開できるようにする。"""
        self.reader.resume()


if __name__ == "__main__":
    # 手動取得：プロジェクトルートで .venv/bin/python -m monitors.chat_gpt_monitor
    # GUIを使わず1回だけ取得し、認証情報を含まない整形済みの値を表示する。
    import json
    monitor = ChatGptMonitor()
    try:
        print(json.dumps(monitor.refresh(), ensure_ascii=False, indent=2))
    finally:
        monitor.close()
