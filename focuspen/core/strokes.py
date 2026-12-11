"""笔顺中线数据：从 hanzi-writer-data 的 medians 提取。

坐标约定：源数据为 1024×1024、y 向上；这里映射到字格（x 左、y 为基线）。
数据许可见 assets/licenses/ARPHICPL.TXT。
"""
from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QPointF

from ..config import asset_path

DATA_FILE = "stroke_medians.json"


class StrokeBook:
    def __init__(self) -> None:
        self._data: dict[str, list] | None = None

    def load(self) -> None:
        if self._data is not None:
            return
        path: Path = asset_path(DATA_FILE)
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            self._data = raw if isinstance(raw, dict) else {}
        except Exception:
            self._data = {}

    def has(self, ch: str) -> bool:
        self.load()
        return bool(self._data and ch in self._data)

    def raw(self, ch: str) -> list:
        self.load()
        if not self._data:
            return []
        return self._data.get(ch, []) or []

    def strokes(
        self,
        ch: str,
        x: float,
        baseline: float,
        advance: float,
        font_px: float,
        ascent: float,
        descent: float,
    ) -> list[list[QPointF]]:
        """把 1024 坐标映射到字格；返回按书写顺序排列的笔画折线。"""
        raw = self.raw(ch)
        if not raw:
            return []
        top = baseline - ascent * 0.98
        height = max(2.0, ascent * 0.98 + descent * 0.95)
        # 字形按 em 方格铺开，并在字符前进宽度里居中
        box_w = max(2.0, font_px)
        left = x + (advance - box_w) * 0.5
        out: list[list[QPointF]] = []
        for stroke in raw:
            pts: list[QPointF] = []
            for p in stroke:
                try:
                    mx, my = float(p[0]), float(p[1])
                except (TypeError, ValueError, IndexError):
                    continue
                px = left + (mx / 1024.0) * box_w
                py = top + (1.0 - my / 1024.0) * height
                pts.append(QPointF(px, py))
            if len(pts) == 1:
                pts.append(QPointF(pts[0]))
            if len(pts) >= 2:
                out.append(pts)
        return out


STROKES = StrokeBook()
