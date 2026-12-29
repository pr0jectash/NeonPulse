"""取得処理やGUIに依存しない、数値の表示書式。"""

import math


def format_rate(bytes_per_second):
    """バイト毎秒をB/s・KiB/s・MiB/sなどに整形する。bit/sとは区別する。"""
    if bytes_per_second is None or not math.isfinite(bytes_per_second):
        return "—"
    value = max(0, bytes_per_second)
    units = ("B", "KiB", "MiB", "GiB", "TiB")
    for unit in units:
        if value < 1024 or unit == units[-1]:
            return f"{value:.1f} {unit}/s"
        value /= 1024
