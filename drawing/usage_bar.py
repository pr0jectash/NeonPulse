"""横棒02の描画素材。棒の上に使用率、下に目盛り付きの細い発光トラック。"""

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPen

from config.theme import PROCESS_COLOR, PROCESS_FONT_FAMILY, PROCESS_VALUE_FONT_PIXELS


def usage_bar_rect(bounds):
    """セル内の下側に横棒の描画領域を確保する。"""
    return QRectF(bounds.left() + 9, bounds.bottom() - 13, max(1, bounds.width() - 18), 6)


def draw_usage_track(painter, bounds):
    """消灯トラックと区切りの目盛りを描く。寸法ごとの固定画像にできる。"""
    painter.save()
    area = usage_bar_rect(bounds)
    painter.fillRect(area, QColor("#112932"))
    painter.setPen(QPen(QColor("#33505B"), .8))
    for fraction in (.25, .5, .75, 1):
        x = area.left() + area.width() * fraction
        painter.drawLine(x, area.top() - 2, x, area.bottom() + 2)
    painter.restore()


def draw_usage_value(painter, bounds, value, displayed_value, color=PROCESS_COLOR):
    """実測値を棒の上に表示し、補間中の値に応じて下の点灯部分を伸ばす。"""
    painter.save()
    font = QFont(PROCESS_FONT_FAMILY)
    font.setPixelSize(PROCESS_VALUE_FONT_PIXELS)
    painter.setFont(font)
    painter.setPen(QColor(color))
    painter.drawText(QRectF(bounds.left() + 9, bounds.top() + 4, bounds.width() - 18, 21),
                     Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                     "—" if value is None else f"{value:.1f}%")
    if value is not None and displayed_value > 0:
        area = usage_bar_rect(bounds)
        lit = QRectF(area)
        lit.setWidth(area.width() * max(0, min(100, displayed_value)) / 100)
        shade = QColor(color)
        glow = QColor(shade)
        glow.setAlpha(25)
        painter.fillRect(lit.adjusted(-1, -3, 1, 3), glow)
        gradient = QLinearGradient(area.topLeft(), area.topRight())
        gradient.setColorAt(0, shade.darker(160))
        gradient.setColorAt(1, shade)
        painter.fillRect(lit, gradient)
        painter.setPen(QPen(shade.lighter(155), 1))
        painter.drawLine(lit.topLeft(), lit.topRight())
    painter.restore()
