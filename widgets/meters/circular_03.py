"""GPU使用率の3方向リング。外側だけが回り、使用率に応じて半径も広がる。

起動: プロジェクト直下で .venv/bin/python main.py
GpuMainView → set_value() / set_temperature() → drawing/gpu_meters.py
"""

import math

from PySide6.QtCore import QPointF

from config.settings import GPU_OUTER_MIN_SCALE
from drawing.gpu_meters import draw_gpu_fixed_mask, draw_gpu_gauge, draw_gpu_rotor_mask
from widgets.meters.gpu_meter_base import GpuMeterBase


class Circular03(GpuMeterBase):
    DESIGN_KEY = "circular03-gpu-v2"
    ROTATES = True

    def __init__(self):
        """GPU温度の補足を用意する。補間・Timerは共通のGpuMeterBaseへ任せる。"""
        super().__init__()
        self.set_temperature(None)

    def set_temperature(self, value):
        """中央に温度を表示する。リングの色は温度ではなくGPU使用率を基準にする。"""
        valid = value is not None and math.isfinite(value)
        self.detail_label.setText(f"{value:.0f} °C" if valid else "— °C")

    def outer_scale(self):
        """補間中の使用率から外側の半径倍率を計算する。100%を超えても広がりすぎない。"""
        minimum = max(.65, min(1, GPU_OUTER_MIN_SCALE))
        return minimum + (1 - minimum) * max(0, min(100, self._display_value)) / 100

    def _draw_mask(self, painter):
        """回転しない中央ゲージと発光の素材を呼ぶ。"""
        draw_gpu_fixed_mask(painter, self._x, self._y, self._radius, self._scale)

    def _draw_rotor(self, painter):
        """3方向のリングを描く。形は一度保存し、回転・拡大では描き直さない。"""
        draw_gpu_rotor_mask(painter, self._x, self._y, self._radius, self._scale)

    def _draw_live(self, painter, color):
        """中心を基準に外側だけを回転・拡大し、内側には使用率ゲージを重ねる。"""
        painter.save()
        painter.translate(self._x, self._y)
        painter.rotate(self._rotation)
        factor = self.outer_scale()
        painter.scale(factor, factor)
        painter.drawPixmap(QPointF(-self._x, -self._y), self._rotor)
        painter.restore()
        if self._has_value:
            draw_gpu_gauge(painter, self._x, self._y, self._radius, self._scale, self._display_value, color)
