"""ストレージの幾何学模様。機器取得やTimerを持たず、形・水位・光を描く。"""

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainterPath, QPen


def storage_path(kind, area):
    """M.2は細長い結晶、SSDは六角形、HDDは円形の模様にする。"""
    cx, cy = area.center().x(), area.center().y()
    w, h = area.width(), area.height()
    path = QPainterPath()
    if kind == "HDD":
        path.addEllipse(area)
        return path
    points = ((.5, 0), (.83, .16), (.83, .84), (.5, 1), (.17, .84), (.17, .16)) if kind == "M.2" else (
        (.25, 0), (.75, 0), (1, .5), (.75, 1), (.25, 1), (0, .5))
    path.moveTo(QPointF(area.left() + points[0][0] * w, area.top() + points[0][1] * h))
    for x, y in points[1:]:
        path.lineTo(QPointF(cx + (x - .5) * w, cy + (y - .5) * h))
    path.closeSubpath()
    return path


def draw_storage_tracks(painter, kind, area):
    """暗い内部の回路・同心円を描く。数値と色が変わっても使い回せる背景。"""
    painter.save()
    path = storage_path(kind, area)
    painter.fillPath(path, QColor("#0B1821"))
    painter.setClipPath(path)
    painter.setPen(QPen(QColor("#223946"), .8))
    center = area.center()
    if kind == "HDD":
        for scale in (.32, .60, .80):
            painter.drawEllipse(center, area.width() * scale / 2, area.height() * scale / 2)
        for angle in (0, 120, 240):
            radians = math.radians(angle)
            painter.drawLine(center, QPointF(center.x() + math.cos(radians) * area.width() / 2,
                                           center.y() + math.sin(radians) * area.height() / 2))
    else:
        painter.drawLine(QPointF(center.x(), area.top()), QPointF(center.x(), area.bottom()))
        for fraction in (.25, .5, .75):
            y = area.top() + area.height() * fraction
            painter.drawLine(QPointF(area.left(), y), QPointF(center.x(), y + 7))
            painter.drawLine(QPointF(center.x(), y + 7), QPointF(area.right(), y))
    painter.restore()


def draw_storage_glow_mask(painter, kind, area):
    """白い光のマスクを一度描く。Widgetが色を付け、背景へ広がる光を再利用する。"""
    painter.save()
    painter.setBrush(Qt.BrushStyle.NoBrush)
    path = storage_path(kind, area)
    for width, alpha in ((28, 4), (22, 7), (16, 14), (10, 25), (5, 65), (1.6, 255)):
        painter.setPen(QPen(QColor(255, 255, 255, alpha), width, Qt.PenStyle.SolidLine,
                            Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawPath(path)
    painter.restore()


def draw_storage_fill(painter, kind, area, usage, color):
    """幾何学模様を容器として、下から使用容量の高さまで発光する水位を描く。"""
    if usage is None or usage <= 0:
        return
    painter.save()
    painter.setClipPath(storage_path(kind, area))
    level = area.bottom() - area.height() * max(0, min(100, usage)) / 100
    top, bottom = QColor(color), QColor(color)
    top.setAlpha(125)
    bottom.setAlpha(30)
    gradient = QLinearGradient(0, level, 0, area.bottom())
    gradient.setColorAt(0, top)
    gradient.setColorAt(1, bottom)
    painter.fillRect(QRectF(area.left(), level, area.width(), area.bottom() - level), gradient)
    painter.setPen(QPen(QColor(color), 2))
    painter.drawLine(QPointF(area.left(), level), QPointF(area.right(), level))
    painter.restore()
