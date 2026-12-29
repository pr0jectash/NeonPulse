"""使用率を共通の色へ変換する。データ取得やアニメーションは行わない。"""

import math

from PySide6.QtGui import QColor

from config.theme import CYAN, ORANGE, RED


COLOR_STOPS = (
    (50.0, CYAN),
    (60.0, "#38EB70"),
    (70.0, "#FFE34D"),
    (80.0, ORANGE),
    (100.0, RED),
)


def usage_color(value):
    """50%まではシアン。以後はHSVで緑→黄→橙→赤を滑らかにつなぐ。

    表示用に補間した使用率を渡すと、数値・リング・関連文字が同じ色で動く。
    """
    if value is None or not math.isfinite(value) or value <= 50:
        return QColor(CYAN)
    value = min(value, 100.0)
    for (start, first), (end, second) in zip(COLOR_STOPS, COLOR_STOPS[1:]):
        if value <= end:
            if value == end:
                return QColor(second)
            fraction = (value - start) / (end - start)
            h1, s1, v1, a1 = QColor(first).getHsvF()
            h2, s2, v2, a2 = QColor(second).getHsvF()
            hue_delta = (h2 - h1 + .5) % 1.0 - .5
            return QColor.fromHsvF(
                (h1 + hue_delta * fraction) % 1.0,
                s1 + (s2 - s1) * fraction,
                v1 + (v2 - v1) * fraction,
                a1 + (a2 - a1) * fraction,
            ).toRgb()
    return QColor(RED)
