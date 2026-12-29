"""2系列の速度グラフ用素材。CPUグラフとは別のグリッド・線・発光を使う。"""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainterPath, QPen

from config.theme import BACKGROUND_COLOR, NETWORK_FONT_FAMILY, TEXT_SECONDARY
from utils.formatter import format_rate


def draw_dual_grid(painter, bounds, area, maximum, duration):
    """細かな点線のグリッドと共通スケールを描く。両系列は同じ速度軸で比較する。"""
    painter.save()
    painter.fillRect(bounds, QColor(BACKGROUND_COLOR))
    painter.setFont(QFont(NETWORK_FONT_FAMILY, 7))
    painter.setPen(QColor(TEXT_SECONDARY))
    painter.drawText(QRectF(8, 5, bounds.width() - 16, 19), Qt.AlignmentFlag.AlignLeft,
                     f"DUPLEX / {duration:g}s")
    painter.drawText(QRectF(8, 5, bounds.width() - 16, 19), Qt.AlignmentFlag.AlignRight,
                     format_rate(maximum))
    painter.setPen(QPen(QColor("#193541"), 1, Qt.PenStyle.DotLine))
    for fraction in (.25, .5, .75):
        y = area.bottom() - area.height() * fraction
        painter.drawLine(QPointF(area.left(), y), QPointF(area.right(), y))
    for fraction in (.25, .5, .75):
        x = area.left() + area.width() * fraction
        painter.drawLine(QPointF(x, area.top()), QPointF(x, area.bottom()))
    painter.setPen(QPen(QColor("#245062"), 1))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawRect(area)
    painter.setPen(QColor(TEXT_SECONDARY))
    painter.drawText(QRectF(8, bounds.height() - 21, 80, 18), Qt.AlignmentFlag.AlignLeft, f"−{duration:g}s")
    painter.drawText(QRectF(bounds.width() - 65, bounds.height() - 21, 57, 18),
                     Qt.AlignmentFlag.AlignRight, "NOW")
    painter.restore()


def draw_rate_series(painter, area, samples, now, duration, maximum, color, dashed=False):
    """時刻と速度から折れ線を描く。Noneは欠測のため、前後をつなげない。"""
    painter.save()
    painter.setClipRect(area.adjusted(-2, -2, 2, 2))
    segments, points = [], []
    last_valid = False
    for timestamp, value in samples:
        age = now - timestamp
        last_valid = value is not None and 0 <= age <= duration
        if not last_valid:
            if points:
                segments.append(points)
                points = []
            continue
        points.append(QPointF(area.right() - age / duration * area.width(),
                             area.bottom() - max(0, min(value / maximum, 1)) * area.height()))
    if points:
        segments.append(points)
    shade = QColor(color)
    glow = QColor(shade)
    glow.setAlpha(35)
    top, bottom = QColor(shade), QColor(shade)
    top.setAlpha(22)
    bottom.setAlpha(0)
    gradient = QLinearGradient(0, area.top(), 0, area.bottom())
    gradient.setColorAt(0, top)
    gradient.setColorAt(1, bottom)
    style = Qt.PenStyle.DashLine if dashed else Qt.PenStyle.SolidLine
    for segment in segments:
        path = QPainterPath(segment[0])
        for point in segment[1:]:
            path.lineTo(point)
        fill = QPainterPath(path)
        fill.lineTo(segment[-1].x(), area.bottom())
        fill.lineTo(segment[0].x(), area.bottom())
        fill.closeSubpath()
        painter.fillPath(fill, gradient)
        painter.setPen(QPen(glow, 5))
        painter.drawPath(path)
        painter.setPen(QPen(shade, 1.6, style))
        painter.drawPath(path)
    if segments and last_valid:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(shade)
        painter.drawEllipse(segments[-1][-1], 2.5, 2.5)
    painter.restore()
