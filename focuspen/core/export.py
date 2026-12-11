"""导出 PDF：矢量字、A4、300dpi，字体随字体文件嵌入。"""
from __future__ import annotations

import math
import random
from pathlib import Path

from PySide6.QtCore import QMarginsF, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QPageSize,
    QPainter,
    QPdfWriter,
    QPen,
)

from ..config import (
    FONT_SIZES,
    MARGIN_BOTTOM,
    MARGIN_LEFT,
    MARGIN_RIGHT,
    MARGIN_TOP,
    PAGE_H,
    PAGE_W,
    page_number_text,
)
from ..ui.fonts import BOOK
from ..ui.paper import NIGHT_BASE, PAPERS, PaperSpec
from .layout import LayoutEngine
from .model import PenDocument

def _mix_color(base: str, fg: tuple[int, int, int], alpha: float) -> QColor:
    """把前景色按 alpha 混到纸色上，得到不依赖透明通道的实色。"""
    b = QColor(base)
    a = max(0.0, min(1.0, alpha))
    return QColor(
        int(round(b.red() * (1 - a) + fg[0] * a)),
        int(round(b.green() * (1 - a) + fg[1] * a)),
        int(round(b.blue() * (1 - a) + fg[2] * a)),
    )


def export_document(doc: PenDocument, path: Path | str, settings=None) -> Path:
    out = Path(path)
    if out.suffix.lower() != ".pdf":
        out = out.with_suffix(".pdf")
    if out.parent and not out.parent.exists():
        out.parent.mkdir(parents=True, exist_ok=True)

    font_px = FONT_SIZES.get(doc.font_size, 18) * 96.0 / 72.0
    font = BOOK.make_font(doc.font, font_px)
    vertical = doc.writing_mode == "vertical"
    engine = LayoutEngine(font, font_px, vertical=vertical)
    layout = engine.build(doc.text, 1)

    dpi = 900
    texture = "clean"
    border = True
    if settings is not None:
        try:
            dpi = int(settings.get("export_dpi", 900))
        except (TypeError, ValueError):
            dpi = 900
        texture = str(settings.get("export_texture", "clean"))
        border = bool(settings.get("export_border", True))
    dpi = max(300, min(1200, dpi))
    scale_pdf = dpi / 96.0

    writer = QPdfWriter(str(out))
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setResolution(dpi)
    writer.setPageMargins(QMarginsF(0, 0, 0, 0))
    writer.setTitle(doc.title or "未命名")
    writer.setCreator("专注记 FocusPen")

    painter = QPainter(writer)
    if not painter.isActive():
        raise RuntimeError("无法创建 PDF 文件")
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

    spec = PAPERS.get(doc.paper, PAPERS["ruled"])
    night = bool(settings.get("night", False)) if settings is not None else False
    show_pn = bool(settings.get("page_numbers.show", True)) if settings is not None else True
    pn_pos = str(settings.get("page_numbers.position", "bottom_center")) if settings else "bottom_center"
    pn_fmt = str(settings.get("page_numbers.format", "number")) if settings else "number"
    total = len(layout.pages)
    pn_font = BOOK.make_font("wenkai", font_px * 0.40)
    for i, page in enumerate(layout.pages):
        if i > 0:
            writer.newPage()
        painter.save()
        painter.scale(scale_pdf, scale_pdf)
        _draw_paper(
            painter, spec, engine, font_px, night,
            texture=texture, border=border,
        )
        painter.setFont(font)
        painter.setPen(QColor("#EDE6D6" if night else "#1C1C22"))
        if vertical:
            for line in page.lines:
                for g in line.glyphs:
                    painter.drawText(QPointF(g.x, g.y), g.ch)
        else:
            for line in page.lines:
                if not line.glyphs:
                    continue
                painter.drawText(
                    QPointF(line.glyphs[0].x, line.y),
                    doc.text[line.start : line.end],
                )
        if show_pn:
            painter.setFont(pn_font)
            painter.setPen(QColor("#D8D0C0" if night else "#6F6A60"))
            text = page_number_text(i, total, pn_fmt)
            y = PAGE_H - MARGIN_BOTTOM * 0.44
            if pn_pos == "bottom_right":
                painter.drawText(
                    QRectF(PAGE_W - MARGIN_RIGHT - 160, y - 16, 160, 24),
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                    text,
                )
            else:
                painter.drawText(
                    QRectF(0, y - 16, PAGE_W, 24),
                    Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter,
                    text,
                )
        painter.restore()

    painter.end()
    return out


def _draw_paper(
    p: QPainter,
    spec: PaperSpec,
    engine: LayoutEngine,
    font_px: float,
    night: bool = False,
    texture: str = "clean",
    border: bool = True,
) -> None:
    base = NIGHT_BASE.get(spec.key, "#24221D") if night else spec.base
    p.fillRect(QRectF(0, 0, PAGE_W, PAGE_H), QColor(base))

    # 极淡纤维：只用实色细线，不用渐变，避免 PDF 把 alpha 渲染成实心色块。
    if texture == "fiber" and spec.texture in ("xuan", "vintage"):
        rnd = random.Random(77 if spec.texture == "xuan" else 1907)
        fg = (150, 122, 76) if spec.texture == "xuan" else (150, 108, 55)
        if night:
            fg = (230, 215, 180)
        alpha = (0.06 if spec.texture == "xuan" else 0.08) if not night else 0.04
        p.setPen(QPen(_mix_color(base, fg, alpha), 0.5))
        count = 260 if spec.texture == "xuan" else 180
        for _ in range(count):
            x = rnd.uniform(0, PAGE_W)
            y = rnd.uniform(0, PAGE_H)
            ln = rnd.uniform(14, 130)
            p.drawLine(QPointF(x, y), QPointF(x + ln, y))
        if spec.texture == "vintage":
            p.setPen(QPen(_mix_color(base, fg, alpha * 0.55), 0.4))
            for _ in range(14):
                y = rnd.uniform(MARGIN_TOP, PAGE_H - MARGIN_BOTTOM)
                x = rnd.uniform(0, PAGE_W * 0.5)
                p.drawLine(QPointF(x, y), QPointF(x + rnd.uniform(60, 220), y))

    left = MARGIN_LEFT
    right = PAGE_W - MARGIN_RIGHT
    top = MARGIN_TOP - 6
    bottom = PAGE_H - MARGIN_BOTTOM + 6

    if engine.vertical:
        cp = engine.column_pitch
        step = engine.char_step
        cols = engine.columns_per_page
        right0 = PAGE_W - MARGIN_RIGHT - font_px
        line_color = (
            QColor(212, 206, 190, 40) if night else QColor(*spec.rule)
        )
        if spec.kind in ("ruled", "grid", "manuscript"):
            p.setPen(QPen(line_color, 0.8))
            for k in range(cols):
                x = right0 - k * cp + font_px * 0.5
                p.drawLine(
                    QPointF(x, MARGIN_TOP), QPointF(x, PAGE_H - MARGIN_BOTTOM)
                )
        if spec.kind in ("grid", "manuscript"):
            p.setPen(QPen(line_color, 0.65))
            y = MARGIN_TOP
            while y <= PAGE_H - MARGIN_BOTTOM + 0.1:
                p.drawLine(QPointF(left, y), QPointF(right, y))
                y += step
        if spec.margin is not None:
            p.setPen(
                QPen(
                    QColor(205, 120, 120, 62) if night else QColor(*spec.margin),
                    1.0,
                )
            )
            p.drawLine(
                QPointF(right, MARGIN_TOP),
                QPointF(right, PAGE_H - MARGIN_BOTTOM),
            )
        return

    if spec.kind == "ruled":
        p.setPen(QPen(QColor(212, 206, 190, 40) if night else QColor(*spec.rule), 0.9))
        for i in range(engine.lines_per_page):
            y = engine.baseline0 + i * engine.pitch + font_px * 0.24
            p.drawLine(QPointF(left, y), QPointF(right, y))
        if spec.key == "vintage":
            p.setPen(QPen(QColor(150, 116, 74, 50), 0.7))
            p.drawLine(QPointF(left, MARGIN_TOP - 14), QPointF(right, MARGIN_TOP - 14))
            p.drawLine(QPointF(left, MARGIN_TOP - 11), QPointF(right, MARGIN_TOP - 11))

    if spec.kind == "grid":
        p.setPen(QPen(QColor(212, 206, 190, 40) if night else QColor(*spec.rule), 0.75))
        if spec.key == "manuscript":
            row_top = engine.baseline0 - font_px * 0.92
            row_bottom = row_top + engine.lines_per_page * engine.pitch
            x = left
            while x <= right + 0.1:
                p.drawLine(QPointF(x, row_top), QPointF(x, row_bottom))
                x += font_px
            for i in range(engine.lines_per_page + 1):
                y = row_top + i * engine.pitch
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
        p.setPen(QPen(QColor(205, 120, 120, 62) if night else QColor(*spec.margin), 1.0))
        x = MARGIN_LEFT - 26
        p.drawLine(QPointF(x, MARGIN_TOP - 10), QPointF(x, PAGE_H - MARGIN_BOTTOM + 12))
        if spec.key == "manuscript":
            p.setPen(QPen(QColor(150, 108, 76, 120), 0.9))
            p.drawLine(QPointF(left, MARGIN_TOP - 18), QPointF(right, MARGIN_TOP - 18))
            p.drawLine(QPointF(left, MARGIN_TOP - 18), QPointF(left, bottom))

    if border:
        edge_fg = (255, 255, 255) if night else (0, 0, 0)
        p.setPen(QPen(_mix_color(base, edge_fg, 0.08), 0.6))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(QRectF(0.4, 0.4, PAGE_W - 0.8, PAGE_H - 0.8))
