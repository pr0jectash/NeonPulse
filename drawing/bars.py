"""複数の横棒の描画素材。CPUの個数や取得処理、表示値の補間は知らない。"""

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient

from config.theme import BACKGROUND_COLOR, FONT_FAMILY, TEXT_SECONDARY


def bar_rect(index, rows, columns, width, row_height=22):
    """番号・値の余白を含め、列を上から埋める横棒の位置を返す。"""
    column, row = divmod(index, rows)
    column_width = width / columns
    return QRectF(column * column_width + 24, row * row_height + 6, column_width - 70, 10)


def draw_bar_tracks(painter, bounds, rectangles, labels, row_height=22):
    """消灯部分と番号を描く。固定画像としてキャッシュできる素材。"""
    painter.save()
    painter.fillRect(bounds, QColor(BACKGROUND_COLOR))
    painter.setFont(QFont(FONT_FAMILY, 8))
    for rectangle, label in zip(rectangles, labels):
        painter.fillRect(rectangle, QColor("#102630"))
        painter.setPen(QColor(TEXT_SECONDARY))
        painter.drawText(QRectF(rectangle.left() - 24, rectangle.top() - 6, 20, row_height),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, label)
    painter.restore()


def draw_bar_values(painter, rectangles, values, colors, row_height=22):
    """点灯部分と数値を描く。色の決め方やアニメーションは呼び出し側に任せる。"""
    painter.save()
    painter.setFont(QFont(FONT_FAMILY, 8))
    for rectangle, value, color in zip(rectangles, values, colors):
        shade = QColor(color)
        gradient = QLinearGradient(rectangle.left(), 0, rectangle.right(), 0)
        gradient.setColorAt(0, shade.darker(155))
        gradient.setColorAt(1, shade)
        lit = QRectF(rectangle)
        lit.setWidth(rectangle.width() * max(0, min(100, value)) / 100)
        painter.fillRect(lit, gradient)
        painter.setPen(shade.lighter(125))
        painter.drawText(QRectF(rectangle.right() + 4, rectangle.top() - 6, 37, row_height),
                         Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{value:.0f}%")
    painter.restore()


def draw_bar_placeholder(painter, bounds, text):
    """棒に渡す値がないときのメッセージを中央に描く。"""
    painter.save()
    painter.setFont(QFont(FONT_FAMILY, 8))
    painter.setPen(QColor(TEXT_SECONDARY))
    painter.drawText(bounds, Qt.AlignmentFlag.AlignCenter, text)
    painter.restore()
