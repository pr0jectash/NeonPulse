"""drawingの枠素材を、レイアウトを収められるWidgetとして使う。"""

from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QWidget

from config.theme import CYAN
from widgets.render_cache import render_cache
from drawing.frames import draw_panel_frame


class PanelFrame(QWidget):
    def __init__(self, parent=None, accent=CYAN):
        """パネル背景の色とキャッシュを用意する。タイマーは持たない。"""
        super().__init__(parent)
        self._accent = accent
        self._cache_key = None
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)

    def _draw_background(self, painter):
        """Widgetの寸法をdrawingの枠素材へ渡す。"""
        draw_panel_frame(painter, self.rect(), self._accent)

    def paintEvent(self, event):
        """サイズ・DPIが変わったときだけ枠を描き直し、子Widgetの背景として合成する。"""
        key = (self.width(), self.height(), self.devicePixelRatioF(), self._accent)
        if key != self._cache_key:
            self._background = render_cache.get(
                ("panel-frame-v1", self._accent), self.size(), key[2], self._draw_background,
            )
            self._cache_key = key
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self._background)
