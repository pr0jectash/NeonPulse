"""時刻付きの系列を描く素材。履歴の保存やWidgetの更新周期は管理しない。"""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainterPath, QPen

from config.theme import BACKGROUND_COLOR, CYAN, FONT_FAMILY, TEXT_SECONDARY


def draw_history_grid(painter, bounds, area, duration_seconds, title):
    """背景・0/50/100の目盛り・時間軸を描く。タイトルと時間幅は外から受け取る。"""
    painter.save()
    painter.fillRect(bounds, QColor(BACKGROUND_COLOR))
    painter.setFont(QFont(FONT_FAMILY, 8))
    painter.setPen(QColor(TEXT_SECONDARY))
    painter.drawText(33, 13, title)
    for value in (0, 50, 100):
        y = area.bottom() - value / 100 * area.height()
        painter.setPen(QColor(TEXT_SECONDARY))
        painter.drawText(QRectF(0, y - 8, 28, 16),
                         Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, str(value))
        painter.setPen(QPen(QColor("#18313C"), 1))
        painter.drawLine(QPointF(area.left(), y), QPointF(area.right(), y))
    painter.setPen(QColor(TEXT_SECONDARY))
    painter.drawText(QRectF(33, bounds.height() - 19, 70, 16),
                     Qt.AlignmentFlag.AlignLeft, f"−{duration_seconds:g}s")
    painter.drawText(QRectF(bounds.width() - 60, bounds.height() - 19, 49, 16),
                     Qt.AlignmentFlag.AlignRight, "NOW")
    painter.restore()


def draw_history_series(painter, area, samples, now, duration_seconds, color=CYAN):
    """(時刻, 値)の列を描く。範囲外・未取得の点では線を分け、データは変更しない。"""
    painter.save()
    painter.setClipRect(area.adjusted(-3, -3, 3, 3))
    segments, points = [], []
    last_is_valid = False
    for timestamp, value in samples:
        age = now - timestamp
        last_is_valid = 0 <= age <= duration_seconds and value is not None
        if not last_is_valid:
            if points:
                segments.append(points)
                points = []
            continue
        points.append(QPointF(
            area.right() - age / duration_seconds * area.width(),
            area.bottom() - max(0, min(100, value)) / 100 * area.height(),
        ))
    if points:
        segments.append(points)
    shade = QColor(color)
    top, bottom = QColor(shade), QColor(shade)
    top.setAlpha(48)
    bottom.setAlpha(0)
    gradient = QLinearGradient(0, area.top(), 0, area.bottom())
    gradient.setColorAt(0, top)
    gradient.setColorAt(1, bottom)
    for segment in segments:
        path = QPainterPath(segment[0])
        for point in segment[1:]:
            path.lineTo(point)
        fill = QPainterPath(path)
        fill.lineTo(segment[-1].x(), area.bottom())
        fill.lineTo(segment[0].x(), area.bottom())
        fill.closeSubpath()
        painter.fillPath(fill, gradient)
        painter.setPen(QPen(shade, 1.7))
        painter.drawPath(path)
    if segments and last_is_valid:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(shade)
        painter.drawEllipse(segments[-1][-1], 2.3, 2.3)
    painter.restore()
