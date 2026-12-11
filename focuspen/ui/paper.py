"""纸张：六种纸的底纹与格线（离屏缓存，按缩放生成）。"""
from __future__ import annotations

import math
import random
from collections import OrderedDict
from dataclasses import dataclass

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QImage,
    QLinearGradient,
    QPainter,
    QPen,
    QPixmap,
    QRadialGradient,
)

from ..config import MARGIN_BOTTOM, MARGIN_LEFT, MARGIN_RIGHT, MARGIN_TOP, PAGE_H, PAGE_W


@dataclass(frozen=True)
class PaperSpec:
    key: str
    name: str
    base: str
    kind: str                 # ruled / grid / manuscript / none
    rule: tuple[int, int, int, int]
    margin: tuple[int, int, int, int] | None
    texture: str              # plain / xuan / vintage
    fiber: tuple[int, int, int, int] | None = None


PAPERS: dict[str, PaperSpec] = {
    "ruled": PaperSpec(
        "ruled", "横线本", "#FCFAF3", "ruled",
        (122, 157, 198, 82), (206, 138, 138, 62), "plain", (150, 130, 100, 10),
    ),
    "xuan": PaperSpec(
        "xuan", "宣纸", "#F8F2E2", "none",
        (0, 0, 0, 0), None, "xuan", (150, 120, 72, 12),
    ),
    "grid": PaperSpec(
        "grid", "方格纸", "#FDFCF7", "grid",
        (136, 166, 192, 66), None, "plain", (140, 130, 110, 9),
    ),
    "blank": PaperSpec(
        "blank", "空白纸", "#FEFDF8", "none",
        (0, 0, 0, 0), None, "plain", (150, 135, 110, 9),
    ),
    "vintage": PaperSpec(
        "vintage", "复古信纸", "#F2E6CE", "ruled",
        (150, 116, 74, 88), (166, 112, 82, 60), "vintage", (150, 110, 60, 18),
    ),
    "manuscript": PaperSpec(
        "manuscript", "中国稿纸", "#FBFCF5", "grid",
        (108, 164, 118, 78), (198, 92, 92, 100), "plain", (120, 140, 110, 9),
    ),
}

_cache: "OrderedDict[tuple, QPixmap]" = OrderedDict()
_MAX_CACHE = 10

NIGHT_BASE = {
    "ruled": "#25231E",
    "xuan": "#242019",
    "grid": "#232320",
    "blank": "#24221D",
    "vintage": "#2A2418",
    "manuscript": "#23261F",
}


def paper_spec(key: str) -> PaperSpec:
    return PAPERS.get(key, PAPERS["ruled"])


def render_paper(
    key: str,
    font_px: float,
    pitch: float,
    baseline0: float,
    lines_per_page: int,
    scale: float,
    night: bool = False,
    vertical: bool = False,
    column_pitch: float = 0.0,
    char_step: float = 0.0,
    columns_per_page: int = 0,
) -> QPixmap:
    """scale = 设备像素比 * 页面缩放。返回带 DPR 的纸面位图。"""
    if scale <= 0:
        scale = 1.0
    ck = (
        key,
        round(font_px, 2),
        round(pitch, 2),
        round(baseline0, 2),
        int(lines_per_page),
        round(scale, 3),
        bool(night),
        bool(vertical),
        round(column_pitch, 2),
        round(char_step, 2),
        int(columns_per_page),
    )
    hit = _cache.get(ck)
    if hit is not None:
        _cache.move_to_end(ck)
        return hit

    spec = paper_spec(key)
    W = max(2, int(math.ceil(PAGE_W * scale)))
    H = max(2, int(math.ceil(PAGE_H * scale)))
    pm = QPixmap(W, H)
    pm.setDevicePixelRatio(scale)
    pm.fill(Qt.GlobalColor.transparent)

    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

    base = NIGHT_BASE.get(key, "#24221D") if night else spec.base
    p.fillRect(QRectF(0, 0, PAGE_W, PAGE_H), QColor(base))
    _draw_texture(p, spec, scale, night)
    _draw_rules(
        p, spec, font_px, pitch, baseline0, lines_per_page, night,
        vertical, column_pitch, char_step, columns_per_page,
    )
    _draw_binding(p, night)
    _draw_edges(p, spec, night)
    p.end()

    _cache[ck] = pm
    while len(_cache) > _MAX_CACHE:
        _cache.popitem(last=False)
    return pm


# ----------------------------------------------------------------------
def _draw_rules(
    p: QPainter,
    spec: PaperSpec,
    font_px: float,
    pitch: float,
    baseline0: float,
    lines_per_page: int,
    night: bool = False,
    vertical: bool = False,
    column_pitch: float = 0.0,
    char_step: float = 0.0,
    columns_per_page: int = 0,
) -> None:
    left = MARGIN_LEFT
    right = PAGE_W - MARGIN_RIGHT
    top = MARGIN_TOP - 6
    bottom = PAGE_H - MARGIN_BOTTOM + 6
    rule_col = QColor(212, 206, 190, 40) if night else None
    margin_col = QColor(205, 120, 120, 62) if night else None

    if vertical:
        cp = column_pitch or font_px * 1.70
        step = char_step or font_px * 1.04
        cols = columns_per_page or max(
            1, int((PAGE_W - MARGIN_LEFT - MARGIN_RIGHT) / cp)
        )
        right0 = PAGE_W - MARGIN_RIGHT - font_px
        top_v = MARGIN_TOP
        bottom_v = PAGE_H - MARGIN_BOTTOM
        line_color = rule_col if night else QColor(*spec.rule)
        if spec.kind in ("ruled", "grid", "manuscript"):
            p.setPen(QPen(line_color, 0.8))
            for k in range(cols):
                x = right0 - k * cp + font_px * 0.5
                p.drawLine(QPointF(x, top_v), QPointF(x, bottom_v))
        if spec.kind in ("grid", "manuscript"):
            p.setPen(QPen(line_color, 0.65))
            y = top_v
            while y <= bottom_v + 0.1:
                p.drawLine(QPointF(MARGIN_LEFT, y), QPointF(right, y))
                y += step
        if spec.margin is not None:
            p.setPen(
                QPen(
                    margin_col if night else QColor(*spec.margin),
                    1.0,
                )
            )
            p.drawLine(QPointF(right, top_v), QPointF(right, bottom_v))
        return

    if spec.kind == "ruled":
        p.setPen(QPen(rule_col if night else QColor(*spec.rule), 0.9))
        for i in range(lines_per_page):
            y = baseline0 + i * pitch + font_px * 0.24
            p.drawLine(QPointF(left, y), QPointF(right, y))
        if spec.key == "vintage":
            y = MARGIN_TOP - 14
            p.setPen(QPen(QColor(210, 200, 180, 34) if night else QColor(150, 116, 74, 50), 0.7))
            p.drawLine(QPointF(left, y), QPointF(right, y))
            p.drawLine(QPointF(left, y + 3), QPointF(right, y + 3))

    if spec.kind == "grid":
        color = rule_col if night else QColor(*spec.rule)
        p.setPen(QPen(color, 0.75))
        if spec.key == "manuscript":
            # 稿纸：竖格按字宽，横格对齐书写行
            row_top = baseline0 - font_px * 0.92
            row_bottom = row_top + lines_per_page * pitch
            x = left
            while x <= right + 0.1:
                p.drawLine(QPointF(x, row_top), QPointF(x, row_bottom))
                x += font_px
            for i in range(lines_per_page + 1):
                y = row_top + i * pitch
                p.drawLine(QPointF(left, y), QPointF(right, y))
        else:
            x = left
            while x <= right + 0.1:
                p.drawLine(QPointF(x, top), QPointF(x, bottom))
                x += font_px
            y = top
            while y <= bottom + 0.1:
                p.drawLine(QPointF(left, y), QPointF(right, y))
                y += font_px

    if spec.margin is not None:
        color = margin_col if night else QColor(*spec.margin)
        p.setPen(QPen(color, 1.0))
        x = MARGIN_LEFT - 26
        p.drawLine(QPointF(x, MARGIN_TOP - 10), QPointF(x, PAGE_H - MARGIN_BOTTOM + 12))
        if spec.key == "vintage":
            p.drawLine(QPointF(x + 3, MARGIN_TOP - 10), QPointF(x + 3, PAGE_H - MARGIN_BOTTOM + 12))
        if spec.key == "manuscript":
            p.setPen(QPen(QColor(150, 108, 76, 120), 0.9))
            p.drawLine(QPointF(left, MARGIN_TOP - 18), QPointF(right, MARGIN_TOP - 18))
            p.drawLine(QPointF(left, MARGIN_TOP - 18), QPointF(left, bottom))


def _draw_texture(p: QPainter, spec: PaperSpec, scale: float, night: bool = False) -> None:
    if night:
        _grain(p, spec, scale, max_alpha=4, seed=19)
        for rect, grad in _edge_gradients(22, QColor(0, 0, 0, 26)):
            p.fillRect(rect, grad)
        return
    if spec.texture == "xuan":
        _xuan_texture(p, scale)
    elif spec.texture == "vintage":
        _vintage_texture(p, scale)
    else:
        _grain(p, spec, scale, max_alpha=7, seed=11)


def _grain(p: QPainter, spec: PaperSpec, scale: float, max_alpha: int, seed: int) -> None:
    rng = np.random.default_rng(seed)
    lw, lh = 180, 255
    alpha = rng.integers(0, max_alpha + 1, (lh, lw), dtype=np.uint8)
    arr = np.zeros((lh, lw, 4), dtype=np.uint8)
    r, g, b = spec.fiber[:3] if spec.fiber else (130, 115, 92)
    arr[..., 0] = r
    arr[..., 1] = g
    arr[..., 2] = b
    arr[..., 3] = alpha
    img = QImage(arr.tobytes(), lw, lh, lw * 4, QImage.Format.Format_RGBA8888)
    img = img.scaled(
        max(2, int(PAGE_W * scale)),
        max(2, int(PAGE_H * scale)),
        Qt.AspectRatioMode.IgnoreAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    p.drawImage(QRectF(0, 0, PAGE_W, PAGE_H), img)


def _xuan_texture(p: QPainter, scale: float) -> None:
    _grain(p, PAPERS["xuan"], scale, max_alpha=6, seed=31)
    rng = np.random.default_rng(77)
    # 云斑：低频噪声放大
    lw, lh = 64, 92
    a = rng.integers(0, 13, (lh, lw), dtype=np.uint8)
    arr = np.zeros((lh, lw, 4), dtype=np.uint8)
    arr[..., 0] = 158
    arr[..., 1] = 130
    arr[..., 2] = 82
    arr[..., 3] = a
    img = QImage(arr.tobytes(), lw, lh, lw * 4, QImage.Format.Format_RGBA8888).scaled(
        max(2, int(PAGE_W * scale)),
        max(2, int(PAGE_H * scale)),
        Qt.AspectRatioMode.IgnoreAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    p.drawImage(QRectF(0, 0, PAGE_W, PAGE_H), img)

    # 长纤维
    rnd = random.Random(2024)
    for _ in range(260):
        x = rnd.uniform(0, PAGE_W)
        y = rnd.uniform(0, PAGE_H)
        ln = rnd.uniform(14, 120)
        ang = rnd.uniform(-0.05, 0.05)
        alpha = rnd.randint(4, 12)
        p.setPen(QPen(QColor(150, 122, 76, alpha), rnd.uniform(0.4, 0.9)))
        p.drawLine(QPointF(x, y), QPointF(x + ln * math.cos(ang), y + ln * math.sin(ang)))

    # 四边微暗
    for rect, grad in _edge_gradients(26, QColor(120, 92, 52, 16)):
        p.fillRect(rect, grad)


def _vintage_texture(p: QPainter, scale: float) -> None:
    _grain(p, PAPERS["vintage"], scale, max_alpha=10, seed=53)
    rnd = random.Random(1907)
    for _ in range(26):
        cx = rnd.uniform(0, PAGE_W)
        cy = rnd.uniform(0, PAGE_H)
        rad = rnd.uniform(50, 190)
        grad = QRadialGradient(QPointF(cx, cy), rad)
        col = QColor(150, 108, 55, rnd.randint(10, 26))
        grad.setColorAt(0, col)
        grad.setColorAt(1, QColor(150, 108, 55, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(grad)
        p.drawEllipse(QPointF(cx, cy), rad, rad * rnd.uniform(0.5, 1.0))
    p.setBrush(Qt.BrushStyle.NoBrush)
    for rect, grad in _edge_gradients(42, QColor(92, 62, 30, 46)):
        p.fillRect(rect, grad)


def _edge_gradients(width: float, color: QColor):
    out = []
    c0 = QColor(color)
    c0.setAlpha(0)
    g = QLinearGradient(0, 0, width, 0)
    g.setColorAt(0, color)
    g.setColorAt(1, c0)
    out.append((QRectF(0, 0, width, PAGE_H), g))
    g = QLinearGradient(PAGE_W, 0, PAGE_W - width, 0)
    g.setColorAt(0, color)
    g.setColorAt(1, c0)
    out.append((QRectF(PAGE_W - width, 0, width, PAGE_H), g))
    g = QLinearGradient(0, 0, 0, width)
    g.setColorAt(0, color)
    g.setColorAt(1, c0)
    out.append((QRectF(0, 0, PAGE_W, width), g))
    g = QLinearGradient(0, PAGE_H, 0, PAGE_H - width)
    g.setColorAt(0, color)
    g.setColorAt(1, c0)
    out.append((QRectF(0, PAGE_H - width, PAGE_W, width), g))
    return out


def _draw_binding(p: QPainter, night: bool = False) -> None:
    g = QLinearGradient(0, 0, 34, 0)
    if night:
        g.setColorAt(0, QColor(0, 0, 0, 90))
        g.setColorAt(0.55, QColor(0, 0, 0, 34))
        g.setColorAt(1, QColor(0, 0, 0, 0))
    else:
        g.setColorAt(0, QColor(70, 55, 35, 34))
        g.setColorAt(0.55, QColor(70, 55, 35, 10))
        g.setColorAt(1, QColor(70, 55, 35, 0))
    p.fillRect(QRectF(0, 0, 34, PAGE_H), g)
    p.setPen(QPen(QColor(0, 0, 0, 24) if night else QColor(60, 48, 30, 18), 1))
    p.drawLine(QPointF(1.2, 0), QPointF(1.2, PAGE_H))


def _draw_edges(p: QPainter, spec: PaperSpec, night: bool = False) -> None:
    p.setPen(QPen(QColor(220, 210, 190, 26) if night else QColor(0, 0, 0, 22), 1))
    p.drawRect(QRectF(0.5, 0.5, PAGE_W - 1, PAGE_H - 1))
    if night:
        return
    # 右上角极轻的纸页高光
    g = QRadialGradient(QPointF(PAGE_W - 40, 30), 120)
    g.setColorAt(0, QColor(255, 255, 255, 40))
    g.setColorAt(1, QColor(255, 255, 255, 0))
    p.fillRect(QRectF(PAGE_W - 220, 0, 220, 220), g)
