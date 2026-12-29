"""横棒02。CPU/RAMの両セルを同じDelegateで描く。セルごとのWidget・Timerは作らない。"""

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QStyledItemDelegate

from widgets.render_cache import render_cache
from drawing.usage_bar import draw_usage_track, draw_usage_value


class UsageBarDelegate(QStyledItemDelegate):
    def paint(self, painter, option, index):
        """見えているCPU/RAMセルだけ描画する。補間値はモデルから受け取る。"""
        painter.save()
        if index.data(Qt.ItemDataRole.BackgroundRole):
            painter.fillRect(option.rect, QColor(index.data(Qt.ItemDataRole.BackgroundRole)))
        bounds = QRectF(0, 0, option.rect.width(), option.rect.height())
        ratio = painter.device().devicePixelRatioF()
        track = render_cache.get("usage-bar02-v1", option.rect.size(), ratio,
                                 lambda tool: draw_usage_track(tool, bounds))
        painter.drawPixmap(option.rect.topLeft(), track)
        draw_usage_value(painter, QRectF(option.rect), index.data(Qt.ItemDataRole.UserRole),
                         index.data(Qt.ItemDataRole.UserRole + 1) or 0)
        painter.restore()
