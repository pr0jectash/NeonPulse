"""VRAM専用。24個のメモリーバンクが下から順に点灯する円形メーター。

起動: プロジェクト直下で .venv/bin/python main.py
GpuMainView → set_value() → drawing/gpu_meters.py
"""

from drawing.gpu_meters import draw_vram_gauge, draw_vram_mask
from widgets.meters.gpu_meter_base import GpuMeterBase


class Circular04(GpuMeterBase):
    DESIGN_KEY = "circular04-vram"

    def __init__(self):
        """VRAMの補足を表示する。回転はせず、使用率が変わる間だけ補間する。"""
        super().__init__()
        self.detail_label.setText("VRAM")

    def _draw_mask(self, painter):
        """24個の消灯バンクと四隅の装飾をキャッシュ用に描く。"""
        draw_vram_mask(painter, self._x, self._y, self._radius, self._scale)

    def _draw_live(self, painter, color):
        """取得済みなら使用率分のバンクを点灯する。欠測時に偽の0%は描かない。"""
        if self._has_value:
            draw_vram_gauge(painter, self._x, self._y, self._radius, self._scale, self._display_value, color)
