"""System専用の名前ラベル。Ubuntu SansのNeonPulseを描き、Pだけ明滅させる。"""

import math

from PySide6.QtCore import QElapsedTimer, QEvent, QSize, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter
from PySide6.QtWidgets import QLabel

from config.settings import ANIMATION_FPS, NEON_FLICKER_FPS_RATIO, NEON_FLICKER_SEQUENCE
from config.theme import SYSTEM_NAME_COLOR, SYSTEM_NAME_FONT_FAMILY, SYSTEM_NAME_FONT_PIXELS
from widgets.render_cache import render_cache
from drawing.text import NEON_GLOW_RADIUS, NEON_PADDING, draw_neon_text, neon_text_paths


class NeonNameLabel(QLabel):
    def __init__(self, parent=None):
        """文字・フォントと、FPSの割合に応じて明るさを補間するTimerを準備する。"""
        super().__init__("NeonPulse", parent)
        self._cache_key = None
        self._color = QColor(SYSTEM_NAME_COLOR)
        self._step = 0
        self._p_brightness = NEON_FLICKER_SEQUENCE[0][0]
        self._phase = "hold"
        self._fade_clock = QElapsedTimer()
        # 例: 共通24fps × 0.5 = 12fps。静止中はこの周期では動かさない。
        effective_fps = min(ANIMATION_FPS, max(1, ANIMATION_FPS * NEON_FLICKER_FPS_RATIO))
        self._frame_interval_ms = max(1, round(1000 / effective_fps))
        font = QFont(SYSTEM_NAME_FONT_FAMILY)
        font.setPixelSize(SYSTEM_NAME_FONT_PIXELS)
        font.setWeight(QFont.Weight.Light)
        self.setFont(font)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._advance_flicker)

    def sizeHint(self):
        """フォントの文字幅とグローの余白から、必要なラベル寸法を返す。"""
        metrics = QFontMetricsF(self.font())
        return QSize(round(metrics.horizontalAdvance(self.text())) + NEON_PADDING * 2,
                     round(metrics.height()) + NEON_PADDING * 2)

    def minimumSizeHint(self):
        """ネオンの縁が切れないよう、文字と発光に必要な最小サイズを指定する。"""
        return self.sizeHint()

    def set_color(self, color):
        """表示色を変更する。次の描画で新しい色の素材を取得する。"""
        self._color = QColor(color)
        self._cache_key = None
        self.update()

    def _rebuild_images(self):
        """常時点灯・P点灯・P消灯の3枚だけを作る。毎回発光を計算しない。"""
        text = self.text()
        # 大文字のPを対象にする。他の文字は、画像も描画位置も変えない。
        stable, flicker = neon_text_paths(text, self.font(), self.rect(), text.find("P"))
        ratio = self.devicePixelRatioF()
        base_key = ("neon-name-v2", text, self.font().toString(), self._color.rgba())
        self._stable_image = render_cache.get(
            (base_key, "stable"), self.size(), ratio,
            lambda painter: draw_neon_text(painter, stable, self._color),
        )
        self._p_on_image = render_cache.get(
            (base_key, "on"), self.size(), ratio,
            lambda painter: draw_neon_text(painter, flicker, self._color),
        )
        self._p_off_image = render_cache.get(
            (base_key, "off"), self.size(), ratio,
            lambda painter: draw_neon_text(painter, flicker, self._color, lit=False),
        )
        spread = NEON_GLOW_RADIUS + 2
        self._flicker_rect = flicker.boundingRect().adjusted(-spread, -spread,
                                                           spread, spread).toAlignedRect()

    def paintEvent(self, event):
        """Pの点灯・消灯画像を明るさに応じて合成する。発光画像は作り直さない。"""
        key = (self.width(), self.height(), self.devicePixelRatioF(),
               self.font().toString(), self.text(), self._color.rgba())
        if key != self._cache_key:
            self._rebuild_images()
            self._cache_key = key
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self._stable_image)
        painter.setOpacity(1 - self._p_brightness)
        painter.drawPixmap(0, 0, self._p_off_image)
        painter.setOpacity(self._p_brightness)
        painter.drawPixmap(0, 0, self._p_on_image)

    def _advance_flicker(self):
        """実際の経過時間からPの明るさを求める。待機中は単発、変化中だけFPSで更新。"""
        if not self.isVisible() or self.window().isMinimized():
            self._timer.stop()
            return
        if self._phase == "hold":
            self._step = (self._step + 1) % len(NEON_FLICKER_SEQUENCE)
            self._fade_target, self._fade_duration_ms, _ = NEON_FLICKER_SEQUENCE[self._step]
            self._fade_from = self._p_brightness
            self._fade_clock.start()
            self._phase = "fade"
            self._timer.start(min(self._frame_interval_ms, max(1, self._fade_duration_ms)))
            return

        progress = min(1.0, self._fade_clock.elapsed() / max(1, self._fade_duration_ms))
        # コサイン補間で、明るくなる始まりと終わりもゆっくりにする。
        blend = (1 - math.cos(math.pi * progress)) / 2
        self._p_brightness = self._fade_from + (self._fade_target - self._fade_from) * blend
        if self._cache_key is not None:
            self.update(self._flicker_rect)
        else:
            self.update()
        if progress >= 1:
            self._phase = "hold"
            self._timer.start(max(1, NEON_FLICKER_SEQUENCE[self._step][2]))
        else:
            remaining = self._fade_duration_ms - self._fade_clock.elapsed()
            self._timer.start(min(self._frame_interval_ms, max(1, remaining)))

    def showEvent(self, event):
        """表示が戻ったらPを点灯し、少し間を置いて明滅を始める。"""
        super().showEvent(event)
        self._step = 0
        self._phase = "hold"
        self._p_brightness, _, duration = NEON_FLICKER_SEQUENCE[0]
        self.update()
        if not self.window().isMinimized():
            self._timer.start(duration)

    def hideEvent(self, event):
        """非表示中は明滅のTimerを止める。"""
        super().hideEvent(event)
        self._timer.stop()

    def changeEvent(self, event):
        """フォント変更を反映する。独立ウィンドウとして最小化した場合も停止する。"""
        super().changeEvent(event)
        if event.type() == QEvent.Type.FontChange:
            self._cache_key = None
            self.updateGeometry()
            self.update()
        elif event.type() == QEvent.Type.WindowStateChange:
            if self.window().isMinimized():
                self._timer.stop()
            elif self.isVisible() and not self._timer.isActive():
                self._phase = "hold"
                self._timer.start(max(1, NEON_FLICKER_SEQUENCE[self._step][2]))
