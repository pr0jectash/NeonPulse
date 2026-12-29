"""ネオン文字の素材。文字をパスにし、光の縁と白い芯を重ねて描く。

明滅のタイミングやキャッシュはWidgetが管理する。この素材は文字と色だけを扱う。
"""

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QFontMetricsF, QPainterPath, QPen


NEON_PADDING = 8
# 周囲に広がる光の最大半径。文字の位置やフォント寸法とは別に扱う。
NEON_GLOW_RADIUS = 16


def neon_text_paths(text, font, bounds, flicker_index):
    """左揃え・上下中央の文字を、常時点灯する部分と明滅する1文字に分ける。"""
    metrics = QFontMetricsF(font)
    baseline = bounds.center().y() + (metrics.ascent() - metrics.descent()) / 2
    stable, flicker = QPainterPath(), QPainterPath()
    for index, character in enumerate(text):
        # 前の文字列の幅を使う。Pを消しても後続文字の位置が詰まらない。
        x = bounds.left() + NEON_PADDING + metrics.horizontalAdvance(text[:index])
        path = QPainterPath()
        path.addText(QPointF(x, baseline), font, character)
        (flicker if index == flicker_index else stable).addPath(path)
    return stable, flicker


def draw_neon_text(painter, path, color, lit=True):
    """点灯時は幅の違う光を重ね、消灯時は暗いネオン管の輪郭だけを残す。"""
    painter.save()
    painter.setBrush(Qt.BrushStyle.NoBrush)
    shade = QColor(color)
    if lit:
        # 背景にも紫の光を薄く広げる。文字の芯・輪郭は従来の素材をそのまま重ねる。
        # 大きい幅ほど透明にし、遠くへ行くほど光が弱くなるようにする。
        for width, alpha in ((NEON_GLOW_RADIUS * 2, 4), (26, 7), (20, 12), (16, 16)):
            spill = QColor(shade)
            spill.setAlpha(alpha)
            painter.setPen(QPen(spill, width, Qt.PenStyle.SolidLine,
                                Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.drawPath(path)
        # グローの画像は最初に一度だけ描き、明滅時には保存済みの画像を切り替える。
        for width, alpha in ((12, 8), (8, 16), (5, 35), (3, 90)):
            glow = QColor(shade)
            glow.setAlpha(alpha)
            painter.setPen(QPen(glow, width, Qt.PenStyle.SolidLine,
                                Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.drawPath(path)
        fill = QColor(shade)
        fill.setAlpha(80)
        painter.fillPath(path, fill)
        painter.setPen(QPen(shade.lighter(140), 1.4))
        painter.drawPath(path)
        painter.setPen(QPen(QColor(255, 220, 255), .65))
        painter.drawPath(path)
    else:
        dark = shade.darker(450)
        dark.setAlpha(150)
        painter.setPen(QPen(dark, 1))
        painter.drawPath(path)
    painter.restore()
