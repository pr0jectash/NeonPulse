"""プロセス表のQt表示部品。Delegateで見えるセルのみを描画する。"""

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QAbstractItemView, QFrame, QStyledItemDelegate, QTableView

from config.theme import BACKGROUND_COLOR
from drawing.process_list import draw_process_cell
from widgets.bars.usage_bar import UsageBarDelegate
from widgets.labels.process.header import ProcessHeader


class ProcessTextDelegate(QStyledItemDelegate):
    def paint(self, painter, option, index):
        """名前・PIDのセルだけを描く。コマンドの生データは受け取らない。"""
        painter.save()
        painter.fillRect(option.rect, QColor(index.data(Qt.ItemDataRole.BackgroundRole)))
        draw_process_cell(painter, QRectF(option.rect), index.data() or "",
                          index.data(Qt.ItemDataRole.UserRole) or "", pid=index.column() == 1)
        painter.restore()


class ProcessTable(QTableView):
    def __init__(self, parent=None):
        """専用ヘッダーと2種類のDelegateを置く。セルごとのWidgetは生成しない。"""
        super().__init__(parent)
        self.setHorizontalHeader(ProcessHeader(self))
        self.verticalHeader().hide()
        self.verticalHeader().setDefaultSectionSize(46)
        self.verticalHeader().setMinimumSectionSize(46)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setShowGrid(False)
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        palette = self.palette()
        palette.setColor(QPalette.ColorRole.Base, QColor(BACKGROUND_COLOR))
        palette.setColor(QPalette.ColorRole.Window, QColor(BACKGROUND_COLOR))
        self.setPalette(palette)
        self.setStyleSheet("""
            QTableView {background: #05080A;}
            QScrollBar:vertical {background: #091A22; width: 7px; margin: 0;}
            QScrollBar::handle:vertical {background: #285462; min-height: 22px; border-radius: 3px;}
            QScrollBar::handle:vertical:hover {background: #00AFC3;}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {height: 0;}
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {background: transparent;}
        """)
        self._text_delegate = ProcessTextDelegate(self)
        self._bar_delegate = UsageBarDelegate(self)
        for column in (0, 1):
            self.setItemDelegateForColumn(column, self._text_delegate)
        for column in (2, 3):
            self.setItemDelegateForColumn(column, self._bar_delegate)

    def resizeEvent(self, event):
        """名前に広めの幅を割り当て、PID・CPU・RAMを同じ位置に揃える。"""
        super().resizeEvent(event)
        width = self.viewport().width()
        widths = [round(width * fraction) for fraction in (.43, .13, .22)]
        widths.append(width - sum(widths))
        for column, pixels in enumerate(widths):
            self.setColumnWidth(column, pixels)
