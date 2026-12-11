"""用 QPainter 现画极简线性图标，避免额外资源。"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap

from .theme import UI_FAMILY


def _icon(draw, color: str = "#4A4A50", size: int = 32) -> QIcon:
    dpr = 2
    pm = QPixmap(size * dpr, size * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    pen = QPen(QColor(color), 1.7)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    draw(p)
    p.end()
    return QIcon(pm)


def icon_shelf() -> QIcon:
    def d(p: QPainter):
        p.drawRoundedRect(QRectF(7, 9, 5, 15), 1, 1)
        p.drawRoundedRect(QRectF(13.5, 7, 5, 17), 1, 1)
        p.drawLine(QPointF(21, 11), QPointF(25.5, 11.6))
        p.drawLine(QPointF(21.7, 24), QPointF(26.2, 23.4))
        p.drawLine(QPointF(21, 11), QPointF(21.7, 24))
        p.drawLine(QPointF(25.5, 11.6), QPointF(26.2, 23.4))
    return _icon(d)


def icon_paper() -> QIcon:
    def d(p: QPainter):
        p.drawRoundedRect(QRectF(8, 6, 16, 20), 1.5, 1.5)
        p.drawLine(QPointF(12, 12), QPointF(20, 12))
        p.drawLine(QPointF(12, 16), QPointF(20, 16))
        p.drawLine(QPointF(12, 20), QPointF(17, 20))
    return _icon(d)


def icon_size() -> QIcon:
    def d(p: QPainter):
        f = QFont(UI_FAMILY)
        f.setPixelSize(17)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("#45454B"))
        p.drawText(QRectF(5, 4, 22, 20), Qt.AlignmentFlag.AlignCenter, "A")
        p.drawLine(QPointF(9, 24), QPointF(23, 24))
    return _icon(d)


def icon_export() -> QIcon:
    def d(p: QPainter):
        p.drawLine(QPointF(16, 7), QPointF(16, 18))
        p.drawLine(QPointF(11, 13.5), QPointF(16, 18.5))
        p.drawLine(QPointF(21, 13.5), QPointF(16, 18.5))
        p.drawLine(QPointF(9, 23), QPointF(23, 23))
        p.drawLine(QPointF(9, 23), QPointF(9, 20))
        p.drawLine(QPointF(23, 23), QPointF(23, 20))
    return _icon(d)


def icon_close() -> QIcon:
    def d(p: QPainter):
        p.drawLine(QPointF(10.5, 10.5), QPointF(21.5, 21.5))
        p.drawLine(QPointF(21.5, 10.5), QPointF(10.5, 21.5))
    return _icon(d)


def icon_minimize() -> QIcon:
    def d(p: QPainter):
        p.drawLine(QPointF(10, 16), QPointF(22, 16))
    return _icon(d)


def icon_maximize() -> QIcon:
    def d(p: QPainter):
        p.drawRoundedRect(QRectF(10, 10, 12, 12), 1, 1)
    return _icon(d)


def icon_restore() -> QIcon:
    def d(p: QPainter):
        p.drawRoundedRect(QRectF(9.5, 12, 9.5, 9.5), 1, 1)
        p.drawRoundedRect(QRectF(13, 8.5, 9.5, 9.5), 1, 1)
    return _icon(d)


def icon_rail() -> QIcon:
    def d(p: QPainter):
        p.drawRoundedRect(QRectF(6, 7, 20, 18), 2, 2)
        p.drawLine(QPointF(14, 7), QPointF(14, 25))
        p.drawLine(QPointF(8.5, 11), QPointF(11.5, 11))
        p.drawLine(QPointF(8.5, 15), QPointF(11.5, 15))
        p.drawLine(QPointF(8.5, 19), QPointF(11.5, 19))
    return _icon(d)


def icon_font() -> QIcon:
    def d(p: QPainter):
        f = QFont(UI_FAMILY)
        f.setPixelSize(16)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("#45454B"))
        p.drawText(QRectF(4, 3, 22, 24), Qt.AlignmentFlag.AlignCenter, "字")
        p.setPen(QPen(QColor("#A98455"), 2.0))
        p.drawLine(QPointF(19, 25), QPointF(25, 19))
    return _icon(d)


def icon_gear() -> QIcon:
    def d(p: QPainter):
        p.drawEllipse(QPointF(16, 16), 5, 5)
        for k in range(8):
            import math as _m

            a = _m.pi * k / 4
            p.drawLine(
                QPointF(16 + _m.cos(a) * 8, 16 + _m.sin(a) * 8),
                QPointF(16 + _m.cos(a) * 11, 16 + _m.sin(a) * 11),
            )
    return _icon(d)


def icon_eye() -> QIcon:
    def d(p: QPainter):
        path = QPainterPath()
        path.moveTo(7, 16)
        path.quadTo(16, 7, 25, 16)
        path.quadTo(16, 25, 7, 16)
        p.drawPath(path)
        p.drawEllipse(QPointF(16, 16), 3.2, 3.2)
    return _icon(d)


def icon_swatch(color: str, rule: str | None = None, grid: bool = False) -> QIcon:
    dpr = 2
    pm = QPixmap(44 * dpr, 34 * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setPen(QPen(QColor(0, 0, 0, 38), 1))
    p.setBrush(QColor(color))
    p.drawRoundedRect(QRectF(1, 1, 42, 32), 3, 3)
    if rule:
        p.setPen(QPen(QColor(rule), 0.9))
        if grid:
            for i in range(1, 4):
                x = 4 + i * 8.5
                p.drawLine(QPointF(x, 5), QPointF(x, 29))
            for i in range(4):
                y = 7 + i * 7
                p.drawLine(QPointF(5, y), QPointF(39, y))
        else:
            for i in range(4):
                y = 8 + i * 6
                p.drawLine(QPointF(5, y), QPointF(39, y))
    p.end()
    return QIcon(pm)
