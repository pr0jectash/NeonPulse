"""直線・円・円弧などの基本素材。drawingの複合素材やWidgetから呼び出す。

すべての関数は渡されたQPainterへ描く。値の取得・保持・Timer・キャッシュは持たない。
複合素材はcircular.py / graphs.py / bars.py / frames.pyへ分けている。
"""

import math

from PySide6.QtGui import QPainter, QPen, QColor
from PySide6.QtCore import QPointF, QRectF, Qt

def draw_line(
    painter: QPainter,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    color: str = "#00E5FF",
    width: float = 2.0
):
    """指定した2点の間に直線を描画する"""

    painter.setPen(QPen(QColor(color), width))
    painter.drawLine(
        int(x1), int(y1),
        int(x2), int(y2)
    )


def draw_rect(
    painter: QPainter,
    x: float,
    y: float,
    width: float,
    height: float,
    color: str = "#00E5FF"
):
    """塗りつぶした四角形を描画する"""

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(color))

    painter.drawRect(
        QRectF(x, y, width, height)
    )

def draw_circle(
    painter: QPainter,
    x: float,
    y: float,
    radius: float,
    color: str = "#00E5FF",
    line_width: float = 2.0
):
    """中心座標と半径を指定して円周を描画する"""

    painter.setPen(QPen(QColor(color), line_width))
    painter.setBrush(Qt.BrushStyle.NoBrush)

    painter.drawEllipse(
        QRectF(
            x - radius,
            y - radius,
            radius * 2,
            radius * 2
        )
    )

def draw_arc(
    painter: QPainter,
    x: float,
    y: float,
    radius: float,
    start_angle: float,
    span_angle: float,
    color: str = "#00E5FF",
    line_width: float = 8.0
):
    """
    円弧を描画する。

    x, y        : 円の中心座標
    radius      : 半径
    start_angle : 開始角度（度）
    span_angle  : 描画する角度（度）

    Qtでは0度が右方向。
    正の角度は反時計回り。
    負の角度は時計回り。
    """

    # 円弧の端を平らにする。0%のときに線の端だけが残ることも防ぐ。
    painter.setPen(QPen(
        QColor(color), line_width,
        Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap
    ))
    painter.setBrush(Qt.BrushStyle.NoBrush)

    rect = QRectF(
        x - radius,
        y - radius,
        radius * 2,
        radius * 2
    )

    # QPainterのdrawArcは角度を1/16度単位で指定する。
    painter.drawArc(
        rect,
        round(start_angle * 16),
        round(span_angle * 16)
    )


def point_on_circle(
    x: float,
    y: float,
    radius: float,
    angle: float
) -> QPointF:
    """中心と半径、角度から円周上の座標を返す。

    draw_arcと同じく0度は右、90度は上、正の角度は反時計回り。
    画面のy座標は下向きに増えるため、sinの結果を中心のyから引く。
    """

    radians = math.radians(angle)
    return QPointF(
        x + radius * math.cos(radians),
        y - radius * math.sin(radians)
    )


def draw_radial_line(
    painter: QPainter,
    x: float,
    y: float,
    inner_radius: float,
    outer_radius: float,
    angle: float,
    color: str = "#00E5FF",
    width: float = 1.0
):
    """同じ角度の内側と外側の点を結び、リングの目盛りを1本描く。"""

    painter.setPen(QPen(QColor(color), width))
    # QPointFのまま描けば、ゆっくり回転するときも座標の整数丸めで跳ねない。
    painter.drawLine(
        point_on_circle(x, y, inner_radius, angle),
        point_on_circle(x, y, outer_radius, angle)
    )


def draw_segmented_ring(
    painter: QPainter,
    x: float,
    y: float,
    radius: float,
    rotation: float = 0.0,
    color: str = "#00E5FF",
    line_width: float = 5.0
):
    """教材の外リングを描く。4本の短い円弧と、各先端の突起で構成する。

    rotationは時計回りの回転量（度）。角度の変換をここで行うので、
    呼び出し側は回転量を増やすだけでよい。値の取得やタイマー処理は行わない。
    """

    for index in range(4):
        # 教材では時計回りの角度を使っていたため、Qtの角度に符号を合わせる。
        start_angle = 102 - index * 90 - rotation
        draw_arc(
            painter, x, y, radius,
            start_angle=start_angle,
            span_angle=-47,
            color=color,
            line_width=line_width
        )
        draw_radial_line(
            painter, x, y,
            inner_radius=radius - line_width * 0.4,
            outer_radius=radius + line_width * 1.2,
            angle=start_angle - 46,
            color=color,
            width=line_width * 0.6
        )


def draw_dot(
    painter: QPainter,
    x: float,
    y: float,
    radius: float,
    color: str = "#E8F8FF"
):
    """塗りつぶした小さな円を描く。ゲージの現在位置を示す先端に使う。"""

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(color))
    painter.drawEllipse(QPointF(x, y), radius, radius)
