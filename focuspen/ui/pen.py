"""钢笔绘制（矢量，不依赖图片资源）。"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)


def _barrel_path(L: float, w: float) -> QPainterPath:
    path = QPainterPath()
    x0 = L * 0.27
    x1 = L * 0.965
    r = w * 0.42
    path.moveTo(x0, -w * 0.46)
    path.lineTo(x1 - r, -w * 0.46)
    path.quadTo(x1, -w * 0.46, x1, -w * 0.46 + r)
    path.lineTo(x1, w * 0.46 - r)
    path.quadTo(x1, w * 0.46, x1 - r, w * 0.46)
    path.lineTo(x0, w * 0.46)
    path.closeSubpath()
    return path


def _pen_path(L: float, w: float) -> QPainterPath:
    path = QPainterPath()
    # 笔尖
    path.moveTo(0, 0)
    path.lineTo(L * 0.20, -w * 0.30)
    path.lineTo(L * 0.265, -w * 0.50)
    path.lineTo(L * 0.265, w * 0.50)
    path.lineTo(L * 0.20, w * 0.30)
    path.closeSubpath()
    path.addPath(_barrel_path(L, w))
    return path


def draw_pen(
    p: QPainter,
    tip: QPointF,
    font_px: float,
    opacity: float = 1.0,
    angle: float = 38.0,
    direction: str = "right",
    kind: str = "fountain",
    night: bool = False,
    heading: float = 0.0,
) -> None:
    if opacity <= 0.01:
        return
    L = font_px * 9.2
    w = font_px * 0.60

    p.save()
    p.translate(tip)
    p.rotate((-angle if direction != "left" else angle) + heading)

    # 柔和的落影（多层偏移模拟）
    sil = _pen_path(L, w)
    for i, (dx, dy, a) in enumerate(((1.2, 1.6, 0.028), (2.6, 3.4, 0.022), (4.0, 5.2, 0.016))):
        p.save()
        p.translate(dx, dy)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, int(255 * a * opacity)))
        p.drawPath(sil)
        p.restore()

    p.setOpacity(opacity)

    if kind == "pencil":
        barrel = ("#8B8374", "#5C574E", "#3F3B35", "#6E675C", "#2F2C27")
        grip_c = ("#7A7264", "#4A453E", "#2E2B26")
        nib_c = ("#D8D2C4", "#B0A997", "#8B8374", "#A69E8C", "#6E675C")
        band_c = ("#B8B1A2", "#8A8274", "#A69E8C")
        slit = QColor(40, 36, 30, 210)
        edge = QColor(30, 28, 24, 110)
        tip_c = QColor("#2E2B26")
    elif night:
        barrel = ("#D9D2C2", "#A69E8E", "#6E685C", "#BDB5A4", "#57524A")
        grip_c = ("#8F8778", "#5A544A", "#3A362F")
        nib_c = ("#F0DFAE", "#D3B97C", "#9A7C46", "#E2C98F", "#7A5E30")
        band_c = ("#F0DFAE", "#B09058", "#E0C88E")
        slit = QColor(70, 50, 20, 220)
        edge = QColor(20, 18, 14, 120)
        tip_c = QColor("#E8E1D2")
    else:
        barrel = ("#55555F", "#2A2A31", "#1B1B21", "#3E3E47", "#151519")
        grip_c = ("#3B3B44", "#1E1E24", "#141418")
        nib_c = ("#E7D19A", "#C3A462", "#8F713C", "#D8BE83", "#7A5E30")
        band_c = ("#E3CB91", "#9C7C45", "#D9C088")
        slit = QColor(75, 55, 25, 210)
        edge = QColor(60, 44, 20, 120)
        tip_c = QColor("#1A1A1F")

    # 笔杆
    grad = QLinearGradient(0, -w * 0.5, 0, w * 0.5)
    grad.setColorAt(0.0, QColor(barrel[0]))
    grad.setColorAt(0.18, QColor(barrel[1]))
    grad.setColorAt(0.55, QColor(barrel[2]))
    grad.setColorAt(0.82, QColor(barrel[3]))
    grad.setColorAt(1.0, QColor(barrel[4]))
    p.setPen(QPen(QColor(0, 0, 0, 90), 0.6))
    p.setBrush(grad)
    p.drawPath(_barrel_path(L, w))

    # 握位
    grip = QPainterPath()
    grip.moveTo(L * 0.255, -w * 0.48)
    grip.lineTo(L * 0.335, -w * 0.47)
    grip.lineTo(L * 0.335, w * 0.47)
    grip.lineTo(L * 0.255, w * 0.48)
    grip.closeSubpath()
    g2 = QLinearGradient(0, -w * 0.5, 0, w * 0.5)
    g2.setColorAt(0, QColor(grip_c[0]))
    g2.setColorAt(0.5, QColor(grip_c[1]))
    g2.setColorAt(1, QColor(grip_c[2]))
    p.setBrush(g2)
    p.setPen(Qt.PenStyle.NoPen)
    p.drawPath(grip)

    # 笔尖
    nib = QPainterPath()
    nib.moveTo(0, 0)
    nib.lineTo(L * 0.20, -w * 0.30)
    nib.lineTo(L * 0.262, -w * 0.49)
    nib.lineTo(L * 0.262, w * 0.49)
    nib.lineTo(L * 0.20, w * 0.30)
    nib.closeSubpath()
    ng = QLinearGradient(0, -w * 0.5, 0, w * 0.5)
    ng.setColorAt(0, QColor(nib_c[0]))
    ng.setColorAt(0.28, QColor(nib_c[1]))
    ng.setColorAt(0.55, QColor(nib_c[2]))
    ng.setColorAt(0.78, QColor(nib_c[3]))
    ng.setColorAt(1, QColor(nib_c[4]))
    p.setBrush(ng)
    p.setPen(QPen(edge, 0.5))
    p.drawPath(nib)

    # 笔缝与透气孔
    p.setPen(QPen(slit, max(0.55, font_px * 0.028)))
    p.drawLine(QPointF(L * 0.035, 0), QPointF(L * 0.205, 0))
    p.setBrush(QColor(60, 44, 20, 230) if kind != "pencil" else QColor(40, 36, 30, 230))
    p.setPen(Qt.PenStyle.NoPen)
    rr = font_px * 0.035
    p.drawEllipse(QPointF(L * 0.175, 0), rr, rr)

    # 金环 / 金属环
    p.setPen(Qt.PenStyle.NoPen)
    gold = QLinearGradient(0, -w * 0.5, 0, w * 0.5)
    gold.setColorAt(0, QColor(band_c[0]))
    gold.setColorAt(0.5, QColor(band_c[1]))
    gold.setColorAt(1, QColor(band_c[2]))
    p.setBrush(gold)
    p.drawRect(QRectF(L * 0.715, -w * 0.46, L * 0.022, w * 0.92))

    # 笔身高光
    p.setPen(QPen(QColor(255, 255, 255, 34), max(0.8, font_px * 0.05)))
    p.drawLine(QPointF(L * 0.37, -w * 0.30), QPointF(L * 0.90, -w * 0.30))

    # 笔尖接触点
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(tip_c)
    p.drawEllipse(QPointF(0, 0), max(0.7, font_px * 0.035), max(0.7, font_px * 0.035))

    p.restore()
