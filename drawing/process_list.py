"""プロセス名とPIDのセル素材。パスの省略やデータ取得は担当しない。"""

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF

from config.theme import PROCESS_COLOR, PROCESS_FONT_FAMILY, PROCESS_NAME_FONT_PIXELS, TEXT_PRIMARY, TEXT_SECONDARY


def draw_process_cell(painter, bounds, text, subtitle="", pid=False):
    """名前は上段、ONLINE/RSSは下段。長いコマンドはセル内で省略表示する。"""
    painter.save()
    font = QFont(PROCESS_FONT_FAMILY)
    font.setPixelSize(PROCESS_NAME_FONT_PIXELS)
    painter.setFont(font)
    painter.setPen(QColor(TEXT_SECONDARY if pid else TEXT_PRIMARY))
    area = bounds.adjusted(9, 0, -9, 0)
    text = QFontMetricsF(font).elidedText(text, Qt.TextElideMode.ElideRight, area.width())
    if pid:
        painter.drawText(area, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, text)
    else:
        painter.drawText(QRectF(area.left(), area.top() + 3, area.width(), 22),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, text)
        font.setPixelSize(9)
        painter.setFont(font)
        painter.setPen(QColor(PROCESS_COLOR if subtitle.startswith("● ONLINE") else TEXT_SECONDARY))
        painter.drawText(QRectF(area.left(), area.top() + 24, area.width(), 17),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, subtitle)
    painter.restore()
