"""Process専用のシアンのネオンヘッダー。固定画像を共通キャッシュで再利用する。"""

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import QHeaderView

from config.theme import BACKGROUND_COLOR, PROCESS_COLOR, PROCESS_FONT_FAMILY, PROCESS_HEADER_FONT_PIXELS
from widgets.render_cache import render_cache
from drawing.text import draw_neon_text, neon_text_paths


class ProcessHeader(QHeaderView):
    def __init__(self, parent=None):
        """4列の見出しを固定の高さで描く。クリックによるソート変更は行わない。"""
        super().__init__(Qt.Orientation.Horizontal, parent)
        self.setFixedHeight(46)
        self.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        self.setMinimumSectionSize(48)
        self.setSectionsClickable(False)
        self._font = QFont(PROCESS_FONT_FAMILY)
        self._font.setPixelSize(PROCESS_HEADER_FONT_PIXELS)

    def paintSection(self, painter, rect, logical_index):
        """文字・フォント・寸法をキーにし、同じネオン文字を描き直さない。"""
        if not rect.isValid():
            return
        text = self.model().headerData(logical_index, Qt.Orientation.Horizontal)
        bounds = QRectF(0, 0, rect.width(), rect.height())

        def draw(tool):
            """ローカル座標で暗い背景・ネオン文字・下端の区切りを描く。"""
            tool.fillRect(bounds, QColor(BACKGROUND_COLOR))
            path, _ = neon_text_paths(text, self._font, bounds, -1)
            draw_neon_text(tool, path, PROCESS_COLOR)
            tool.setPen(QColor("#17424D"))
            tool.drawLine(0, rect.height() - 1, rect.width(), rect.height() - 1)

        image = render_cache.get(("process-header-v1", text, self._font.toString()),
                                 QSize(rect.width(), rect.height()), painter.device().devicePixelRatioF(), draw)
        painter.drawPixmap(rect.topLeft(), image)
