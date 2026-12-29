"""Codex残量バーの素材。細い20本のセルと発光だけを描く。"""

from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QLinearGradient


def _cells(bounds):
    """外側に発光の余白を残し、20本のセルの座標を返す。"""
    inner = QRectF(bounds).adjusted(1, 3, -1, -3)
    step = inner.width() / 20
    return [QRectF(inner.left() + index * step, inner.top(), max(0, step - 2), inner.height())
            for index in range(20)]


def draw_quota_track(painter, bounds, accent):
    """残量に依存しない暗いセルを描く。Widget側で画像として再利用する。"""
    painter.save()
    color = QColor(accent)
    color.setAlpha(24)
    for cell in _cells(bounds):
        painter.fillRect(cell, color)
    painter.restore()


def draw_quota_fill(painter, bounds, remaining, accent):
    """左から残り割合を点灯させる。欠測ではセルを点灯させない。"""
    if remaining is None:
        return
    painter.save()
    cells = _cells(bounds)
    edge = cells[0].left() + (cells[-1].right() - cells[0].left()) * max(0, min(100, remaining)) / 100
    color = QColor(accent)
    dim = QColor(color)
    dim.setAlpha(105)
    gradient = QLinearGradient(bounds.left(), 0, bounds.right(), 0)
    gradient.setColorAt(0, dim)
    gradient.setColorAt(1, color)
    for cell in cells:
        width = min(cell.width(), max(0, edge - cell.left()))
        if width <= 0:
            break
        active = QRectF(cell.left(), cell.top(), width, cell.height())
        glow = QColor(color)
        glow.setAlpha(18)
        painter.fillRect(active.adjusted(-1, -2, 1, 2), glow)
        painter.fillRect(active, gradient)
        painter.fillRect(QRectF(active.left(), active.top(), active.width(), 1), color)
    painter.restore()
