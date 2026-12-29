"""GPU履歴の素材。細かな方眼と、負荷に応じた色の折れ線。"""

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainterPath, QPen

from config.theme import BACKGROUND_COLOR, CYAN, GPU_FONT_FAMILY, TEXT_SECONDARY
from utils.color import usage_color


def draw_gpu_history_grid(painter, bounds, area, duration):
    """0〜100%固定の目盛りと15秒ごとの縦線を描く。データとは別に保存する。"""
    painter.save()
    painter.fillRect(bounds, QColor(BACKGROUND_COLOR))
    font = QFont(GPU_FONT_FAMILY)
    font.setPixelSize(10)
    painter.setFont(font)
    painter.setPen(QColor(TEXT_SECONDARY))
    painter.drawText(30, 13, "HISTORY / GPU LOAD")
    for value in (0, 25, 50, 75, 100):
        y = area.bottom() - value / 100 * area.height()
        if value in (0, 50, 100):
            painter.setPen(QColor(TEXT_SECONDARY))
            painter.drawText(QRectF(0, y - 7, 24, 14), Qt.AlignmentFlag.AlignRight, str(value))
        painter.setPen(QPen(QColor("#18323D"), .7, Qt.PenStyle.DotLine))
        painter.drawLine(QPointF(area.left(), y), QPointF(area.right(), y))
    for index in range(5):
        x = area.left() + index / 4 * area.width()
        painter.drawLine(QPointF(x, area.top()), QPointF(x, area.bottom()))
    painter.setPen(QColor(TEXT_SECONDARY))
    painter.drawText(30, bounds.height() - 5, f"−{duration:g}s")
    painter.drawText(QRectF(bounds.width() - 40, bounds.height() - 18, 32, 14),
                     Qt.AlignmentFlag.AlignRight, "NOW")
    painter.restore()


def gpu_series_segments(area, samples, now, duration):
    """時刻・値の列を点のグループへ変換する。欠測・範囲外では必ず線を分ける。"""
    segments, points = [], []
    for timestamp, value in samples:
        age = now - timestamp
        if value is None or not math.isfinite(value) or not 0 <= age <= duration:
            if points:
                segments.append(points)
                points = []
            continue
        value = max(0, min(100, value))
        points.append((QPointF(area.right() - age / duration * area.width(),
                              area.bottom() - value / 100 * area.height()), value))
    if points:
        segments.append(points)
    return segments


def draw_gpu_history_series(painter, area, samples, now, duration):
    """線分の色はその時の負荷色。薄い塗りつぶしと点の光も1秒ごとに描く。"""
    painter.save()
    painter.setClipRect(area.adjusted(-3, -3, 3, 3))
    gradient = QLinearGradient(0, area.top(), 0, area.bottom())
    upper, lower = QColor(CYAN), QColor(CYAN)
    upper.setAlpha(40)
    lower.setAlpha(0)
    gradient.setColorAt(0, upper)
    gradient.setColorAt(1, lower)
    for segment in gpu_series_segments(area, samples, now, duration):
        path = QPainterPath(segment[0][0])
        for point, _ in segment[1:]:
            path.lineTo(point)
        path.lineTo(segment[-1][0].x(), area.bottom())
        path.lineTo(segment[0][0].x(), area.bottom())
        path.closeSubpath()
        painter.fillPath(path, gradient)
        for (first, _), (second, value) in zip(segment, segment[1:]):
            shade = usage_color(value)
            glow = QColor(shade)
            glow.setAlpha(40)
            for color, width in ((glow, 5), (shade, 1.5)):
                painter.setPen(QPen(color, width))
                painter.drawLine(first, second)
        point, value = segment[-1]
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(usage_color(value))
        painter.drawEllipse(point, 1.8, 1.8)
    painter.restore()
