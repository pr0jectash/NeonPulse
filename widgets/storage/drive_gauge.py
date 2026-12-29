"""容量を下から満たす幾何学メーター。補間の時刻は親Viewから受け取る。"""

import math

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QLabel, QSizePolicy, QVBoxLayout, QWidget

from config.theme import (
    STORAGE_BOTH_COLOR, STORAGE_FONT_FAMILY, STORAGE_IDLE_COLOR,
    STORAGE_READ_COLOR, STORAGE_WRITE_COLOR, TEXT_PRIMARY, TEXT_SECONDARY,
)
from widgets.render_cache import render_cache
from drawing.storage import draw_storage_fill, draw_storage_glow_mask, draw_storage_tracks


class StorageGeometry(QWidget):
    def __init__(self, kind, parent=None):
        """形状と表示値を保持する。機器ごとのTimerは作らない。"""
        super().__init__(parent)
        self.kind = kind
        self.setMinimumSize(76, 142)
        self._color = QColor(STORAGE_IDLE_COLOR)
        self._target_color = QColor(self._color)
        self._start_color = QColor(self._color)
        self._level = self._start_level = self._target_level = 0.0
        self._known = False
        self._cache_key = self._tint_key = None

    def set_values(self, usage, read, write):
        """容量とI/Oの状態を目標へ変換する。両方のI/Oがあれば赤を選ぶ。"""
        self._known = usage is not None and math.isfinite(usage)
        self._start_level = self._level
        self._target_level = max(0, min(100, usage)) if self._known else 0
        self._start_color = QColor(self._color)
        reading, writing = bool(read and read > 0), bool(write and write > 0)
        color = STORAGE_BOTH_COLOR if reading and writing else STORAGE_READ_COLOR if reading else (
            STORAGE_WRITE_COLOR if writing else STORAGE_IDLE_COLOR)
        self._target_color = QColor(color)
        self.update()

    def is_changing(self):
        """目標と表示に差があるときだけ、親Viewへ補間の必要性を知らせる。"""
        return self._color != self._target_color or abs(self._level - self._target_level) > .001

    def advance(self, blend):
        """親から受け取った0〜1の進み具合で、容量とRGB各成分を滑らかに補間する。"""
        self._level = self._start_level + (self._target_level - self._start_level) * blend
        self._color = QColor.fromRgbF(*(
            a + (b - a) * blend for a, b in zip(self._start_color.getRgbF()[:3], self._target_color.getRgbF()[:3])))
        if blend >= 1:
            self._color = QColor(self._target_color)
            self._level = self._target_level
        self.update()

    def _draw_tracks(self, painter):
        """内部の回路・同心円を固定描画の素材へ渡す。"""
        draw_storage_tracks(painter, self.kind, self._area)

    def _draw_glow(self, painter):
        """色を持たない発光マスクを素材へ渡し、描画キャッシュに保存する。"""
        draw_storage_glow_mask(painter, self.kind, self._area)

    def paintEvent(self, event):
        """固定背景と光のマスクを再利用し、水位と現在の色だけを描画する。"""
        key = (self.width(), self.height(), self.devicePixelRatioF())
        if key != self._cache_key:
            width, height = self.width() - 32, self.height() - 32
            if self.kind == "HDD":
                width = height = min(width, height)
            self._area = QRectF((self.width() - width) / 2, (self.height() - height) / 2, width, height)
            self._tracks = render_cache.get(("storage-tracks-v1", self.kind), self.size(), key[-1], self._draw_tracks)
            self._mask = render_cache.get(("storage-glow-v1", self.kind), self.size(), key[-1], self._draw_glow)
            self._cache_key = key
        tint_key = (self._mask.cacheKey(), self._color.rgba())
        if tint_key != self._tint_key:
            self._glow = render_cache.tint(self._mask, self._color)
            self._tint_key = tint_key
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.drawPixmap(0, 0, self._tracks)
        draw_storage_fill(painter, self.kind, self._area, self._level if self._known else None, self._color)
        painter.drawPixmap(0, 0, self._glow)


class StorageDriveGauge(QWidget):
    def __init__(self, kind, parent=None):
        """種類・機器名・容量メーター・使用率を縦に配置する。"""
        super().__init__(parent)
        self.kind = kind
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        self.kind_label = self._label(kind, 12, TEXT_PRIMARY)
        self.device_label = self._label("NO DEVICE", 9, TEXT_SECONDARY)
        self.geometry_widget = StorageGeometry(kind)
        self.usage_label = self._label("—", 20, TEXT_PRIMARY)
        self.capacity_label = self._label("UNAVAILABLE", 9, TEXT_SECONDARY)
        for widget in (self.kind_label, self.device_label, self.geometry_widget, self.usage_label, self.capacity_label):
            layout.addWidget(widget)

    def _label(self, text, pixels, color):
        """文字列で横幅が膨らまない中央揃えのラベルを作る。フォントはconfigから取得。"""
        label = QLabel(text)
        font = QFont(STORAGE_FONT_FAMILY)
        font.setPixelSize(pixels)
        label.setFont(font)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        label.setStyleSheet(f"color: {color}; background: transparent;")
        return label

    def set_data(self, data):
        """実測値を文字と補間目標に渡す。容量表示はマウント済み領域の合計。"""
        self.device_label.setText(data.get("name", "NO DEVICE"))
        usage, used, total = data.get("usage"), data.get("used_bytes"), data.get("total_bytes")
        self.usage_label.setText(f"{usage:.1f}%" if usage is not None else "—")
        self.capacity_label.setText(f"{used / 1024**3:.0f} / {total / 1024**3:.0f} GiB"
                                    if used is not None and total is not None else "UNAVAILABLE")
        mounts = "\n".join(data.get("mountpoints", ()))
        self.setToolTip(f"{data.get('model', '')}\n{mounts}\nCapacity: mounted filesystems")
        self.geometry_widget.set_values(usage, data.get("read_bps"), data.get("write_bps"))
