"""円形メーター02の素材。太い円弧・細い円弧・目盛りの回転リングと内側ゲージ。"""

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainterPath, QPen, QRadialGradient

from drawing.shapes import draw_arc, draw_circle, draw_dot, draw_radial_line, point_on_circle


def _circle_bounds(x, y, radius):
    """円弧パス用に中心と半径をQRectFへ変換する。"""
    return QRectF(x - radius, y - radius, radius * 2, radius * 2)


def _ring_sector(x, y, outer_radius, inner_radius, start, span):
    """外側と内側の円弧をつなぎ、厚みのあるリングの一部分を作る。"""
    path = QPainterPath()
    path.moveTo(point_on_circle(x, y, outer_radius, start))
    path.arcTo(_circle_bounds(x, y, outer_radius), start, span)
    path.lineTo(point_on_circle(x, y, inner_radius, start + span))
    path.arcTo(_circle_bounds(x, y, inner_radius), start + span, -span)
    path.closeSubpath()
    return path


def rotor_ring_path(x, y, radius):
    """参考画像の左の大きな円弧・右の太い円弧・上の細い円弧を組み合わせる。"""
    # 左の端だけ幅を細くし、中央との境界に参考画像のような切り込みを作る。
    path = _ring_sector(x, y, radius, radius * .89, 112, 136)
    path = path.united(_ring_sector(x, y, radius, radius * .76, 125, 110))
    path.addPath(_ring_sector(x, y, radius, radius * .76, 38, -84))
    path.addPath(_ring_sector(x, y, radius, radius * .965, 90, -42))
    return path


def draw_circular02_mask(painter, x, y, radius, scale):
    """固定の薄い発光・内側の消灯トラックを白いマスクとして描く。"""
    painter.save()
    glow = QRadialGradient(x, y, radius * 1.17)
    glow.setColorAt(0, QColor(255, 255, 255, 0))
    glow.setColorAt(.70, QColor(255, 255, 255, 0))
    glow.setColorAt(.88, QColor(255, 255, 255, 14))
    glow.setColorAt(1, QColor(255, 255, 255, 0))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(glow)
    painter.drawEllipse(_circle_bounds(x, y, radius * 1.17))
    painter.setOpacity(.22)
    draw_circle(painter, x, y, radius * .64, color="#FFFFFF", line_width=3 * scale)
    painter.setOpacity(.12)
    draw_circle(painter, x, y, radius * .56, color="#FFFFFF", line_width=.7 * scale)
    painter.restore()


def draw_circular02_rotor_mask(painter, x, y, radius, scale):
    """回転部分の輪郭と光を白く描く。毎フレーム作り直さず、画像を回転して使う。"""
    painter.save()
    path = rotor_ring_path(x, y, radius)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for width, alpha in ((12, 6), (7, 15), (3, 38)):
        painter.setPen(QPen(QColor(255, 255, 255, alpha), width * scale,
                            Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawPath(path)
    painter.fillPath(path, QColor("#FFFFFF"))
    # 右下の空間は細かい放射状の目盛りで埋める。円弧と一緒に画像ごと回転する。
    for index in range(15):
        angle = 270 + index * 2.7
        for width, alpha in ((5, 12), (2.8, 35), (1.25, 210)):
            draw_radial_line(painter, x, y, radius * .87, radius, angle,
                             QColor(255, 255, 255, alpha), width * scale)
    painter.restore()


def draw_circular02_gauge(painter, x, y, radius, scale, value, color):
    """下（270度）から時計回りに進める。100%を超えてもゲージは一周まで。"""
    value = max(0, min(100, value))
    if value <= 0:
        return
    painter.save()
    shade = QColor(color)
    span = -value / 100 * 360
    draw_arc(painter, x, y, radius * .64, 270, span, shade.name(), 3 * scale)
    tip = point_on_circle(x, y, radius * .64, 270 + span)
    draw_dot(painter, tip.x(), tip.y(), 1.5 * scale, shade.lighter(145).name())
    painter.restore()
