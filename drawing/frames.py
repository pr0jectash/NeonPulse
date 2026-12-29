"""パネル用の背景・枠の素材。Widgetの配置やデータは扱わない。"""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPen

from config.theme import BACKGROUND_COLOR, CYAN


def draw_panel_frame(painter, bounds, accent=CYAN):
    """暗い背景に細い枠と四隅のアクセントを描く。固定画像として再利用できる。"""
    painter.save()
    painter.fillRect(bounds, QColor(BACKGROUND_COLOR))
    rectangle = QRectF(bounds).adjusted(.5, .5, -.5, -.5)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QColor("#18313C"), 1))
    painter.drawRect(rectangle)
    painter.setPen(QPen(QColor(accent), 1.5))
    for x, dx in ((rectangle.left(), 1), (rectangle.right(), -1)):
        for y, dy in ((rectangle.top(), 1), (rectangle.bottom(), -1)):
            painter.drawLine(QPointF(x, y + dy * 9), QPointF(x, y))
            painter.drawLine(QPointF(x, y), QPointF(x + dx * 20, y))
    painter.restore()
