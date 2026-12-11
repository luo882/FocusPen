"""笔迹显现：沿蛇形路径推进的柔性笔刷遮罩。"""
from __future__ import annotations

import math
import random

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QPainterPath, QPainterPathStroker


def reveal_points(
    ch: str,
    x: float,
    baseline: float,
    advance: float,
    font_px: float,
    ascent: float,
    descent: float,
) -> list[QPointF]:
    top = baseline - ascent * 0.98
    bottom = baseline + descent * 0.95
    h = max(2.0, bottom - top)
    w = max(advance, font_px * 0.3)
    rnd = random.Random((ord(ch) * 7919 + 13) & 0x7FFFFFFF)

    pts: list[QPointF] = []
    if advance < font_px * 0.32:
        # 极窄字（i、l 等）：一笔纵写
        n = 6
        for k in range(n):
            ty = top + h * (0.06 + 0.88 * k / (n - 1))
            tx = x + w * (0.5 + 0.16 * math.sin(k * 1.7))
            pts.append(QPointF(tx + rnd.uniform(-0.02, 0.02) * w, ty))
        return pts

    cjk = advance >= font_px * 0.75
    rows = 3 if cjk else 2
    cols = 5 if cjk else 4
    for r in range(rows):
        ty = top + h * (0.18 + 0.64 * r / (rows - 1))
        xs = [x + w * (0.06 + 0.88 * c / (cols - 1)) for c in range(cols)]
        if r % 2 == 1:
            xs.reverse()
        for i, px in enumerate(xs):
            jitter_x = rnd.uniform(-0.012, 0.012) * w
            jitter_y = rnd.uniform(-0.025, 0.025) * h
            pts.append(QPointF(px + jitter_x, ty + jitter_y))
    return pts


def _cumulative(points: list[QPointF]) -> list[float]:
    out = [0.0]
    total = 0.0
    for a, b in zip(points, points[1:]):
        total += math.hypot(b.x() - a.x(), b.y() - a.y())
        out.append(total)
    return out


def point_at(points: list[QPointF], t: float) -> QPointF:
    if not points:
        return QPointF()
    t = max(0.0, min(1.0, t))
    cum = _cumulative(points)
    total = cum[-1]
    if total <= 0:
        return points[-1]
    target = total * t
    for i in range(1, len(points)):
        if cum[i] >= target:
            seg = cum[i] - cum[i - 1]
            f = 0.0 if seg <= 0 else (target - cum[i - 1]) / seg
            a, b = points[i - 1], points[i]
            return QPointF(a.x() + (b.x() - a.x()) * f, a.y() + (b.y() - a.y()) * f)
    return points[-1]


def reveal_clip(points: list[QPointF], t: float, radius: float) -> QPainterPath:
    """返回已写部分的遮罩轮廓。"""
    if not points:
        return QPainterPath()
    t = max(0.0, min(1.0, t))
    pts = points
    cum = _cumulative(pts)
    total = cum[-1] or 1.0
    target = total * t

    sub = QPainterPath()
    sub.moveTo(pts[0])
    end = pts[0]
    for i in range(1, len(pts)):
        if cum[i] <= target:
            sub.lineTo(pts[i])
            end = pts[i]
        elif cum[i - 1] < target:
            seg = cum[i] - cum[i - 1]
            f = (target - cum[i - 1]) / seg if seg > 0 else 0.0
            a, b = pts[i - 1], pts[i]
            end = QPointF(a.x() + (b.x() - a.x()) * f, a.y() + (b.y() - a.y()) * f)
            sub.lineTo(end)
            break

    stroker = QPainterPathStroker()
    stroker.setWidth(radius * 2.0)
    stroker.setCapStyle(Qt.PenCapStyle.RoundCap)
    stroker.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    clip = stroker.createStroke(sub)
    clip.addEllipse(end, radius, radius)
    if t <= 0.001:
        clip.addEllipse(pts[0], radius * 0.9, radius * 0.9)
    return clip


def reveal_clip_strokes(
    strokes: list[list[QPointF]],
    stroke_i: int,
    t: float,
    radius: float,
) -> QPainterPath:
    """按笔顺逐笔显现：已完成笔画全显，当前笔画显到 t，后续笔画隐藏。"""
    clip = QPainterPath()
    if not strokes:
        return clip
    stroke_i = max(0, min(stroke_i, len(strokes) - 1))
    for s in strokes[:stroke_i]:
        clip = clip.united(reveal_clip(s, 1.0, radius))
    clip = clip.united(reveal_clip(strokes[stroke_i], t, radius))
    return clip


def tangent_deg(points: list[QPointF], t: float) -> float:
    """返回折线在 t 处的切线方向（度，屏幕坐标，向下为正）。"""
    if len(points) < 2:
        return 0.0
    dt = 0.015
    a = point_at(points, max(0.0, t - dt))
    b = point_at(points, min(1.0, t + dt))
    if abs(b.x() - a.x()) < 1e-6 and abs(b.y() - a.y()) < 1e-6:
        return 0.0
    return math.degrees(math.atan2(b.y() - a.y(), b.x() - a.x()))


def brush_radius(font_px: float) -> float:
    return font_px * 0.21
