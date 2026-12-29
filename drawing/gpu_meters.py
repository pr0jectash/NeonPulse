"""GPUの3方向リングと、VRAMのメモリーバンク風リングの描画素材。"""

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainterPath, QPen, QRadialGradient

from drawing.shapes import draw_arc, draw_circle, draw_dot, draw_radial_line, point_on_circle


def draw_gpu_fixed_mask(painter, x, y, radius, scale):
    """GPUメーターの固定の発光と、下から伸びるゲージの消灯背景。"""
    painter.save()
    gradient = QRadialGradient(x, y, radius * 1.13)
    for position, alpha in ((0, 0), (.57, 0), (.86, 14), (1, 0)):
        gradient.setColorAt(position, QColor(255, 255, 255, alpha))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(gradient)
    painter.drawEllipse(QRectF(x - radius * 1.13, y - radius * 1.13, radius * 2.26, radius * 2.26))
    painter.setOpacity(.22)
    draw_circle(painter, x, y, radius * .53, "#FFFFFF", 3 * scale)
    painter.setOpacity(.11)
    draw_circle(painter, x, y, radius * .46, "#FFFFFF", .7 * scale)
    painter.restore()


def draw_gpu_rotor_mask(painter, x, y, radius, scale):
    """3方向の丸い先端と途切れた同心円・細かな歯を白く描く。"""
    painter.save()
    for sector in range(3):
        angle = 90 + sector * 120
        for offset, factor, span, width, alpha in (
                (22, 1.035, -92, .9, 130), (12, .94, -86, 3, 220),
                (0, .82, -69, 1.2, 170)):
            painter.setOpacity(alpha / 255)
            draw_arc(painter, x, y, radius * factor, angle + offset, span, "#FFFFFF", width * scale)
        # 先端は短い円弧に丸い線端を付ける。尖った矢印ではなく、丸みのある光の節。
        bounds = QRectF(x - radius * .94, y - radius * .94, radius * 1.88, radius * 1.88)
        head = QPainterPath()
        head.arcMoveTo(bounds, angle + 19)
        head.arcTo(bounds, angle + 19, -14)
        painter.setOpacity(1)
        for width, alpha in ((15, 10), (11, 35), (7, 255)):
            painter.setPen(QPen(QColor(255, 255, 255, alpha), width * scale,
                                Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(head)
    painter.setOpacity(.55)
    for index in range(36):
        draw_radial_line(painter, x, y, radius * .69, radius * (.76 if index % 3 == 0 else .73),
                         270 - index * 10, "#FFFFFF", 1.5 * scale)
    painter.restore()


def draw_gpu_gauge(painter, x, y, radius, scale, value, color):
    """固定の内側ゲージ。下から時計回りに伸ばし、外リングの拡大とは独立させる。"""
    if value <= 0:
        return
    painter.save()
    span = -min(100, value) / 100 * 360
    draw_arc(painter, x, y, radius * .53, 270, span, color.name(), 3 * scale)
    tip = point_on_circle(x, y, radius * .53, 270 + span)
    draw_dot(painter, tip.x(), tip.y(), 1.7 * scale, color.lighter(145).name())
    painter.restore()


def draw_vram_mask(painter, x, y, radius, scale):
    """24個のメモリーバンクの消灯背景と、四隅の角ばった装飾を描く。"""
    painter.save()
    painter.setOpacity(.14)
    for index in range(24):
        draw_arc(painter, x, y, radius * .81, 270 - index * 15, -11.5, "#FFFFFF", 10 * scale)
    painter.setOpacity(.38)
    for index in range(4):
        angle = 45 + index * 90
        path = QPainterPath(point_on_circle(x, y, radius * .98, angle - 16))
        path.lineTo(point_on_circle(x, y, radius * 1.08, angle))
        path.lineTo(point_on_circle(x, y, radius * .98, angle + 16))
        painter.setPen(QPen(QColor("#FFFFFF"), 1.1 * scale))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)
    painter.setOpacity(.13)
    draw_circle(painter, x, y, radius * .64, "#FFFFFF", .8 * scale)
    painter.restore()


def draw_vram_gauge(painter, x, y, radius, scale, value, color):
    """使用割合の分だけ24バンクを点灯する。最後の1個も滑らかに伸ばす。"""
    painter.save()
    banks = max(0, min(100, value)) / 100 * 24
    for index in range(24):
        fraction = max(0, min(1, banks - index))
        if fraction == 0:
            break
        angle, span = 270 - index * 15, -11.5 * fraction
        for width, alpha in ((16, 16), (13, 30), (10, 255)):
            painter.setOpacity(alpha / 255)
            draw_arc(painter, x, y, radius * .81, angle, span, color.name(), width * scale)
    painter.restore()
