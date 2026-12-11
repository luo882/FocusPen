"""字模位图缓存（按字符 / 字体 / 字号 / 渲染缩放）。"""
from __future__ import annotations

import math
from collections import OrderedDict

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen, QPixmap

from ..config import INK_COLOR


class GlyphCache:
    def __init__(self, ink: str = INK_COLOR, limit: int = 4000):
        self.ink = QColor(ink)
        self.limit = limit
        self._cache: "OrderedDict[tuple, tuple[QPixmap, float, float]]" = OrderedDict()

    def clear(self) -> None:
        self._cache.clear()

    def set_ink(self, ink: str) -> None:
        c = QColor(ink)
        if c != self.ink:
            self.ink = c
            self.clear()

    def get(
        self, ch: str, font: QFont, font_key: str, font_px: float, scale: float
    ) -> tuple[QPixmap, float, float]:
        key = (ch, font_key, round(font_px, 2), round(scale, 2))
        hit = self._cache.get(key)
        if hit is not None:
            self._cache.move_to_end(key)
            return hit

        fm = QFontMetricsF(font)
        adv = fm.horizontalAdvance(ch)
        asc = fm.ascent()
        desc = fm.descent()
        pad = max(4.0, font_px * 0.22)
        w = max(1.0, adv + pad * 2)
        h = max(1.0, asc + desc + pad * 2)

        pm = QPixmap(
            max(2, int(math.ceil(w * scale))),
            max(2, int(math.ceil(h * scale))),
        )
        pm.setDevicePixelRatio(scale)
        pm.fill(Qt.GlobalColor.transparent)

        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        p.setFont(font)

        # 极轻的洇墨层
        bleed = QColor(self.ink)
        bleed.setAlpha(26)
        p.setPen(QPen(bleed))
        p.drawText(QPointF(pad + 0.6, pad + asc + 0.4), ch)

        main = QColor(self.ink)
        main.setAlpha(242)
        p.setPen(QPen(main))
        p.drawText(QPointF(pad, pad + asc), ch)
        p.end()

        result = (pm, -pad, -(pad + asc))
        self._cache[key] = result
        while len(self._cache) > self.limit:
            self._cache.popitem(last=False)
        return result
