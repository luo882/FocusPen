"""排版引擎：文本 -> 页 / 行 / 字格，并给出光标与笔尖坐标。

坐标单位：96dpi 逻辑像素，原点在纸张左上角。
"""
from __future__ import annotations

import dataclasses
from typing import Iterable

from PySide6.QtGui import QFont, QFontMetricsF

from ..config import (
    LINE_SPACING,
    MARGIN_BOTTOM,
    MARGIN_LEFT,
    MARGIN_RIGHT,
    MARGIN_TOP,
    NO_LINE_END,
    NO_LINE_START,
    PAGE_H,
    PAGE_W,
)


@dataclasses.dataclass
class GlyphBox:
    index: int
    ch: str
    x: float
    y: float          # 基线（页面坐标）
    advance: float
    page: int
    line: int


@dataclasses.dataclass
class LineLayout:
    start: int
    end: int          # 不含
    y: float
    page: int
    glyphs: list[GlyphBox]
    index: int        # 全文行号

    @property
    def width(self) -> float:
        return sum(g.advance for g in self.glyphs)


@dataclasses.dataclass
class PageLayout:
    index: int
    lines: list[LineLayout]


@dataclasses.dataclass
class Layout:
    pages: list[PageLayout]
    glyphs: list[GlyphBox | None]
    carets: dict[int, tuple[int, float, float]]
    pitch: float
    baseline0: float
    font_px: float
    ascent: float
    descent: float
    lines_per_page: int
    # 每个显式分页符 (form feed 文本下标, 它打开的页号)
    breaks: list[tuple[int, int]] = dataclasses.field(default_factory=list)
    # 竖排
    vertical: bool = False
    columns_per_page: int = 0
    column_pitch: float = 0.0
    char_step: float = 0.0

    def page_of_index(self, index: int) -> int:
        if not self.carets:
            return 0
        return self.carets.get(max(0, min(index, len(self.glyphs))), (0, 0, 0))[0]

    def caret(self, index: int) -> tuple[int, float, float]:
        if not self.carets:
            return 0, MARGIN_LEFT, self.baseline0
        index = max(0, min(index, len(self.glyphs)))
        if index in self.carets:
            return self.carets[index]
        # 兜底：往前找
        for i in range(index, -1, -1):
            if i in self.carets:
                return self.carets[i]
        return 0, MARGIN_LEFT, self.baseline0

    def line_for_index(self, index: int) -> LineLayout | None:
        # 优先返回“以该位置开头”的行（折行时属于下一行），否则返回包含该位置的行
        for page in self.pages:
            for line in page.lines:
                if line.start == index:
                    return line
        for page in self.pages:
            for line in page.lines:
                if line.start < index <= line.end:
                    return line
        return None

    def page(self, idx: int) -> PageLayout:
        if 0 <= idx < len(self.pages):
            return self.pages[idx]
        return PageLayout(idx, [])


class LayoutEngine:
    def __init__(self, font: QFont, font_px: float, vertical: bool = False):
        self.font = QFont(font)
        self.font_px = float(font_px)
        self.fm = QFontMetricsF(self.font)
        self.ascent = self.fm.ascent()
        self.descent = self.fm.descent()
        self.pitch = self.font_px * LINE_SPACING
        self.baseline0 = (
            MARGIN_TOP + self.ascent + max(0.0, self.pitch - self.fm.height()) / 2.0
        )
        usable = PAGE_H - MARGIN_TOP - MARGIN_BOTTOM
        self.lines_per_page = max(1, int(usable / self.pitch))
        self.vertical = bool(vertical)
        self.column_pitch = self.font_px * 1.70
        self.char_step = self.font_px * 1.04
        usable_w = PAGE_W - MARGIN_LEFT - MARGIN_RIGHT
        usable_h = PAGE_H - MARGIN_TOP - MARGIN_BOTTOM
        self.columns_per_page = max(1, int(usable_w / self.column_pitch))
        self.chars_per_col = max(1, int(usable_h / self.char_step))
        if self.vertical:
            self.lines_per_page = self.columns_per_page
        self._adv_cache: dict[str, float] = {}

    def advance(self, ch: str) -> float:
        v = self._adv_cache.get(ch)
        if v is None:
            v = float(self.fm.horizontalAdvance(ch))
            self._adv_cache[ch] = v
        return v

    # ------------------------------------------------------------------
    def build(self, text: str, min_pages: int = 1) -> Layout:
        if self.vertical:
            return self._build_vertical(text, min_pages)
        left = MARGIN_LEFT
        right = PAGE_W - MARGIN_RIGHT
        max_w = right - left
        pitch = self.pitch
        lines: list[LineLayout] = []

        page_idx = 0
        line_in_page = 0
        cur: list[tuple[int, str, float]] = []
        cur_start = 0
        breaks: list[tuple[int, int]] = []

        def line_y(line_no: int) -> float:
            return self.baseline0 + line_no * pitch

        def flush(items: list[tuple[int, str, float]], start: int) -> None:
            nonlocal page_idx, line_in_page
            y = line_y(line_in_page)
            glyphs: list[GlyphBox] = []
            x = left
            for idx, ch, adv in items:
                glyphs.append(
                    GlyphBox(
                        index=idx,
                        ch=ch,
                        x=x,
                        y=y,
                        advance=adv,
                        page=page_idx,
                        line=len(lines),
                    )
                )
                x += adv
            lines.append(
                LineLayout(
                    start=start,
                    end=(items[-1][0] + 1 if items else start),
                    y=y,
                    page=page_idx,
                    glyphs=glyphs,
                    index=len(lines),
                )
            )
            line_in_page += 1
            if line_in_page >= self.lines_per_page:
                page_idx += 1
                line_in_page = 0

        def cur_width() -> float:
            return sum(a for _, _, a in cur)

        def force_break(moved: list[tuple[int, str, float]], next_index: int) -> None:
            nonlocal cur, cur_start
            flush(cur, cur_start)
            cur = moved
            cur_start = moved[0][0] if moved else next_index

        i = 0
        n = len(text)
        while i < n:
            ch = text[i]
            if ch == "\r":
                i += 1
                continue
            if ch == "\n":
                flush(cur, cur_start)
                cur = []
                i += 1
                cur_start = i
                continue
            if ch == "\f":
                flush(cur, cur_start)
                cur = []
                i += 1
                cur_start = i
                last_page = lines[-1].page if lines else 0
                page_idx = last_page + 1
                line_in_page = 0
                breaks.append((i - 1, page_idx))
                continue
            if ch == "\t":
                ch = " "
            adv = self.advance(ch)

            if cur and cur_width() + adv > max_w:
                moved: list[tuple[int, str, float]] = []
                # 1) 英文单词整体换行
                if _is_word_char(ch):
                    space_pos = -1
                    for k in range(len(cur) - 1, -1, -1):
                        if cur[k][1] == " ":
                            space_pos = k
                            break
                    if space_pos >= 0:
                        moved = cur[space_pos + 1 :]
                        del cur[space_pos + 1 :]
                # 2) 标点禁则
                if not moved:
                    last = cur[-1]
                    if ch in NO_LINE_START and len(cur) > 0:
                        moved = [cur.pop()]
                    elif last[1] in NO_LINE_END and len(cur) > 1:
                        moved = [cur.pop()]
                if not moved:
                    # 整数词或普通断行：直接把当前字放到下一行
                    pass
                force_break(moved, i)

                # 移动过来的内容本身仍可能超宽：不断折行
                while cur and cur_width() + adv > max_w:
                    force_break([], cur[0][0] if cur else i)
                if not cur:
                    cur_start = i

            cur.append((i, ch, adv))
            i += 1

        # 末尾始终有一行（可能是空行），保证笔有落点
        flush(cur, cur_start)

        used_pages = (max(line.page for line in lines) + 1) if lines else 1
        page_count = max(int(min_pages), used_pages)
        pages: list[PageLayout] = [PageLayout(p, []) for p in range(page_count)]
        for line in lines:
            if 0 <= line.page < len(pages):
                pages[line.page].lines.append(line)

        # 光标表
        carets: dict[int, tuple[int, float, float]] = {}
        for line in lines:
            carets[line.start] = (line.page, left, line.y)
            for g in line.glyphs:
                carets[g.index] = (g.page, g.x, g.y)
                carets[g.index + 1] = (g.page, g.x + g.advance, g.y)
        # 保证两端存在
        if 0 not in carets:
            carets[0] = (0, left, self.baseline0)
        end = len(text)
        if end not in carets:
            carets[end] = carets[max(carets)] if carets else (0, left, self.baseline0)

        glyph_list: list[GlyphBox | None] = [None] * len(text)
        for line in lines:
            for g in line.glyphs:
                if 0 <= g.index < len(text):
                    glyph_list[g.index] = g

        return Layout(
            pages=pages,
            glyphs=glyph_list,
            carets=carets,
            pitch=pitch,
            baseline0=self.baseline0,
            font_px=self.font_px,
            ascent=self.ascent,
            descent=self.descent,
            lines_per_page=self.lines_per_page,
            breaks=breaks,
        )

    def _build_vertical(self, text: str, min_pages: int = 1) -> Layout:
        """竖排：第一列在最右，列内自上而下，写满向左换列，再换页。"""
        right0 = PAGE_W - MARGIN_RIGHT - self.font_px
        top0 = MARGIN_TOP + self.ascent
        pitch = self.column_pitch
        step = self.char_step
        per_page = self.columns_per_page
        per_col = self.chars_per_col

        lines: list[LineLayout] = []
        breaks: list[tuple[int, int]] = []
        page_idx = 0
        col_idx = 0
        in_col = 0
        cur: list[tuple[int, str, float]] = []
        cur_start = 0

        def col_x() -> float:
            return right0 - col_idx * pitch

        def flush(items: list[tuple[int, str, float]], start: int) -> None:
            nonlocal in_col
            x = col_x()
            glyphs: list[GlyphBox] = []
            for k, (idx, ch, adv) in enumerate(items):
                gx = x + (self.font_px - adv) / 2.0
                gy = top0 + k * step
                glyphs.append(
                    GlyphBox(
                        index=idx, ch=ch, x=gx, y=gy, advance=adv,
                        page=page_idx, line=len(lines),
                    )
                )
            lines.append(
                LineLayout(
                    start=start,
                    end=(items[-1][0] + 1 if items else start),
                    y=x,
                    page=page_idx,
                    glyphs=glyphs,
                    index=len(lines),
                )
            )
            in_col = 0

        def next_column() -> None:
            nonlocal col_idx, page_idx
            col_idx += 1
            if col_idx >= per_page:
                col_idx = 0
                page_idx += 1

        i = 0
        n = len(text)
        while i < n:
            ch = text[i]
            if ch == "\r":
                i += 1
                continue
            if ch == "\n":
                flush(cur, cur_start)
                cur = []
                i += 1
                cur_start = i
                next_column()
                continue
            if ch == "\f":
                flush(cur, cur_start)
                cur = []
                i += 1
                cur_start = i
                page_idx += 1
                col_idx = 0
                in_col = 0
                breaks.append((i - 1, page_idx))
                continue
            if ch == "\t":
                ch = " "
            if in_col >= per_col:
                flush(cur, cur_start)
                cur = []
                cur_start = i
                next_column()
            cur.append((i, ch, self.advance(ch)))
            in_col += 1
            i += 1

        flush(cur, cur_start)

        used_pages = (max(line.page for line in lines) + 1) if lines else 1
        page_count = max(int(min_pages), used_pages)
        pages: list[PageLayout] = [PageLayout(p, []) for p in range(page_count)]
        for line in lines:
            if 0 <= line.page < len(pages):
                pages[line.page].lines.append(line)

        carets: dict[int, tuple[int, float, float]] = {}
        for line in lines:
            if line.glyphs:
                first = line.glyphs[0]
                carets[line.start] = (line.page, first.x, first.y)
            else:
                carets[line.start] = (line.page, line.y, top0)
            for g in line.glyphs:
                carets[g.index] = (g.page, g.x, g.y)
                carets[g.index + 1] = (g.page, g.x, g.y + step)
        if 0 not in carets:
            carets[0] = (0, right0, top0)
        end = len(text)
        if end not in carets:
            if lines and lines[-1].glyphs:
                g = lines[-1].glyphs[-1]
                carets[end] = (g.page, g.x, g.y + step)
            elif lines:
                carets[end] = (lines[-1].page, lines[-1].y, top0)
            else:
                carets[end] = (0, right0, top0)

        glyph_list: list[GlyphBox | None] = [None] * len(text)
        for line in lines:
            for g in line.glyphs:
                if 0 <= g.index < len(text):
                    glyph_list[g.index] = g

        return Layout(
            pages=pages,
            glyphs=glyph_list,
            carets=carets,
            pitch=pitch,
            baseline0=top0,
            font_px=self.font_px,
            ascent=self.ascent,
            descent=self.descent,
            lines_per_page=per_page,
            breaks=breaks,
            vertical=True,
            columns_per_page=per_page,
            column_pitch=pitch,
            char_step=step,
        )

    # ------------------------------------------------------------------
    def index_at(self, layout: Layout, page: int, x: float, y: float) -> int:
        """点击定位：页内最近的行 + 最近的字符边界。"""
        pl = layout.page(page)
        if not pl.lines:
            return 0
        if layout.vertical:
            best_line = None
            best_dx = float("inf")
            for line in pl.lines:
                if line.glyphs:
                    cx = line.glyphs[0].x + self.font_px / 2.0
                else:
                    cx = line.y + self.font_px / 2.0
                dx = abs(cx - x)
                if dx < best_dx:
                    best_dx = dx
                    best_line = line
            if best_line is None:
                return 0
            if not best_line.glyphs:
                return best_line.start
            best_i = best_line.start
            best_d = float("inf")
            for g in best_line.glyphs:
                if y <= g.y:
                    idx, d = g.index, g.y - y
                else:
                    idx, d = g.index + 1, y - g.y
                if d < best_d:
                    best_d = d
                    best_i = idx
            return min(best_i, len(layout.glyphs))
        line = min(pl.lines, key=lambda ln: abs(ln.y - y))
        best_i = line.start
        best_d = float("inf")
        for idx in range(line.start, line.end + 1):
            if idx in layout.carets:
                _, cx, _ = layout.carets[idx]
                d = abs(cx - x)
                if d < best_d:
                    best_d = d
                    best_i = idx
        if x > MARGIN_LEFT + line.width and line.end >= line.start:
            best_i = line.end
        return best_i

    def horizontal_move(self, layout: Layout, index: int, direction: int) -> int:
        """竖排时左右换列；返回新光标位置。"""
        if not layout.vertical:
            return max(0, min(index + direction, len(layout.glyphs)))
        page, x, y = layout.caret(index)
        target_x = x + direction * self.column_pitch
        return self.index_at(layout, page, target_x, y)

    def vertical_move(self, layout: Layout, index: int, direction: int) -> int:
        if layout.vertical:
            return max(0, min(index + direction, len(layout.glyphs)))
        line = layout.line_for_index(index)
        if line is None:
            return index
        _, cx, _ = layout.caret(index)
        # 相邻行（跨页）
        target: LineLayout | None = None
        if direction < 0:
            if line.index - 1 >= 0:
                prev = _line_by_index(layout, line.index - 1)
                target = prev
        else:
            nxt = _line_by_index(layout, line.index + 1)
            target = nxt
        if target is None:
            return index
        best = target.start
        best_d = float("inf")
        for idx in range(target.start, target.end + 1):
            if idx in layout.carets:
                _, px, _ = layout.carets[idx]
                d = abs(px - cx)
                if d < best_d:
                    best_d = d
                    best = idx
        return best

    def click_page_move(self, layout: Layout, index: int, page_delta: int) -> int:
        page = layout.caret(index)[0] + page_delta
        page = max(0, min(page, len(layout.pages) - 1))
        pl = layout.page(page)
        if not pl.lines:
            return len(layout.glyphs)
        if layout.vertical:
            if page_delta > 0:
                return pl.lines[0].start
            return pl.lines[-1].end
        if page_delta > 0:
            target = pl.lines[0]
        else:
            target = pl.lines[-1]
        _, cx, _ = layout.caret(index)
        best = target.start
        best_d = float("inf")
        for idx in range(target.start, target.end + 1):
            if idx in layout.carets:
                _, px, _ = layout.carets[idx]
                d = abs(px - cx)
                if d < best_d:
                    best_d = d
                    best = idx
        return best


def _line_by_index(layout: Layout, idx: int) -> LineLayout | None:
    for page in layout.pages:
        for line in page.lines:
            if line.index == idx:
                return line
    return None


def _is_word_char(ch: str) -> bool:
    return ch.isascii() and (ch.isalnum() or ch in "'-")


def line_text(text: str, line: LineLayout) -> str:
    return text[line.start : line.end]


def iter_glyphs(layout: Layout) -> Iterable[GlyphBox]:
    for page in layout.pages:
        for line in page.lines:
            yield from line.glyphs
