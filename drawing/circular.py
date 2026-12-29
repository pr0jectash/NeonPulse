"""円形メーターの描画素材。値・色・寸法を受け取り、QPainterへ描く。

Widget、キャッシュ、タイマー、CPUなどの取得元には依存しない。
"""

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QRadialGradient

from drawing.shapes import (
    draw_arc, draw_circle, draw_dot, draw_radial_line,
    draw_segmented_ring, point_on_circle,
)


def draw_circular_mask(painter, x, y, radius, scale):
    """固定の発光・輪郭・目盛りを白いマスクとして描く。着色は呼び出し側で行う。"""
    painter.save()
    glow = QRadialGradient(x, y, radius * 1.18)
    glow.setColorAt(0, QColor(255, 255, 255, 0))
    glow.setColorAt(.55, QColor(255, 255, 255, 0))
    glow.setColorAt(.8, QColor(255, 255, 255, 12))
    glow.setColorAt(1, QColor(255, 255, 255, 0))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(glow)
    painter.drawEllipse(QRectF(x - radius * 1.18, y - radius * 1.18, radius * 2.36, radius * 2.36))
    painter.setOpacity(.12)
    draw_circle(painter, x, y, radius * .80, color="#FFFFFF", line_width=1)
    painter.setOpacity(.25)
    for index in range(4):
        draw_radial_line(painter, x, y, radius * .63, radius * .69,
                         index * 90, color="#FFFFFF")
    painter.setOpacity(.5)
    draw_circle(painter, x, y, radius, color="#FFFFFF", line_width=1.2)
    painter.setOpacity(.18)
    draw_circle(painter, x, y, radius * .91, color="#FFFFFF", line_width=2 * scale)
    painter.setOpacity(.28)
    for index in range(24):
        draw_radial_line(painter, x, y, radius * 1.085, radius * 1.105,
                         index * 15, color="#FFFFFF")
    painter.restore()


def draw_circular_gauge(painter, x, y, radius, scale, rotation, value, color):
    """回転する分割リングと、下から時計回りに進むゲージ・先端を描く。"""
    painter.save()
    shade = QColor(color)
    draw_segmented_ring(painter, x, y, radius, rotation=rotation,
                        color=shade.name(), line_width=5 * scale)
    span = -(value / 100) * 360
    draw_arc(painter, x, y, radius * .91, start_angle=270,
             span_angle=span, color=shade.name(), line_width=2.4 * scale)
    tip = point_on_circle(x, y, radius * .91, 270 + span)
    draw_dot(painter, tip.x(), tip.y(), 3 * scale, color=shade.lighter(150).name())
    painter.restore()
