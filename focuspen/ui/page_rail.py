"""左侧页面预览栏：缩略图、页码、点击定位。"""
from __future__ import annotations

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QMenu, QWidget

from ..config import MARGIN_LEFT, PAGE_H, PAGE_W
from .paper import render_paper
from .theme import INK, INK_SOFT, MUTED, ui_font

MENU_QSS = """
QMenu {
    background: #FBF9F2;
    border: 1px solid rgba(0,0,0,0.16);
    padding: 5px;
    border-radius: 4px;
}
QMenu::item {
    padding: 6px 26px 6px 18px;
    border-radius: 4px;
    color: #3F3F46;
}
QMenu::item:selected {
    background: rgba(92, 72, 48, 0.12);
    color: #1C1C22;
}
QMenu::separator { height: 1px; background: rgba(0,0,0,0.10); margin: 4px 9px; }
"""


class PageRail(QWidget):
    page_clicked = Signal(int)
    page_delete_requested = Signal(int)
    page_copy_requested = Signal(int)
    page_insert_requested = Signal(int, bool)
    hover_changed = Signal(bool)

    WIDTH = 126
    THUMB_W = 86
    THUMB_H = THUMB_W * PAGE_H / PAGE_W
    TOP = 58
    BOTTOM = 16
    GAP = 10
    NUM_H = 16
    SIZES = {"small": (110, 72), "medium": (126, 86), "large": (150, 104)}

    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor
        self._scroll = 0.0
        self._hover = -1
        self._rail_w = self.WIDTH
        self._thumb_w = self.THUMB_W
        self._thumb_h = self.THUMB_H
        self.set_thumb_size(str(editor.settings.get("thumb_size", "medium")))
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCursor(Qt.CursorShape.ArrowCursor)

    # ------------------------------------------------------------------
    def set_thumb_size(self, size: str) -> None:
        key = size if size in self.SIZES else "medium"
        self._rail_w, self._thumb_w = self.SIZES[key]
        self._thumb_h = self._thumb_w * PAGE_H / PAGE_W
        self.setFixedWidth(self._rail_w)
        self.update()

    def _item_h(self) -> float:
        return self._thumb_h + self.GAP + self.NUM_H

    def _page_count(self) -> int:
        lay = self.editor.layout
        return len(lay.pages) if lay else 0

    def _visible_h(self) -> float:
        return max(10.0, self.height() - self.TOP - self.BOTTOM)

    def _max_scroll(self) -> float:
        return max(0.0, self._page_count() * self._item_h() - self._visible_h())

    def _thumb_rect(self, i: int) -> QRectF:
        x = (self._rail_w - self._thumb_w) / 2.0
        y = self.TOP + i * self._item_h() - self._scroll
        return QRectF(x, y, self._thumb_w, self._thumb_h)

    def _index_at(self, y: float) -> int:
        if y < self.TOP or y > self.height() - self.BOTTOM:
            return -1
        rel = y - self.TOP + self._scroll
        i = int(rel // self._item_h())
        if 0 <= i < self._page_count():
            if self._thumb_rect(i).contains(QPointF(self._rail_w / 2.0, y)):
                return i
        return -1

    def _index_at_pos(self, pos: QPointF) -> int:
        return self._index_at(pos.y())

    def _delete_button_rect(self, i: int) -> QRectF:
        r = self._thumb_rect(i)
        return QRectF(r.right() - 17.0, r.top() + 4.0, 15.0, 15.0)

    def _page_is_empty(self, i: int) -> bool:
        lay = self.editor.layout
        if lay is None or i < 0 or i >= len(lay.pages):
            return True
        return not any(line.glyphs for line in lay.page(i).lines)

    # ------------------------------------------------------------------
    def refresh(self) -> None:
        self._scroll = max(0.0, min(self._max_scroll(), self._scroll))
        self._ensure_visible()
        self.update()

    def set_current(self, page: int) -> None:
        self._ensure_visible()
        self.update()

    def _ensure_visible(self) -> None:
        page = getattr(self.editor, "_page_shown", 0)
        top = self.TOP + page * self._item_h() - self._scroll
        bottom = top + self._thumb_h + self.NUM_H
        if top < self.TOP:
            self._scroll = page * self._item_h()
        elif bottom > self.height() - self.BOTTOM:
            self._scroll = (
                page * self._item_h()
                + self._thumb_h
                + self.NUM_H
                - self._visible_h()
            )
        self._scroll = max(0.0, min(self._max_scroll(), self._scroll))

    # ------------------------------------------------------------------
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        g = QLinearGradient(0, 0, 0, self.height())
        if self.editor._night:
            g.setColorAt(0.0, QColor("#2E2B25"))
            g.setColorAt(1.0, QColor("#232119"))
        else:
            g.setColorAt(0.0, QColor("#E9E4D8"))
            g.setColorAt(1.0, QColor("#D7D1C3"))
        p.fillRect(self.rect(), g)
        p.setPen(QPen(QColor(220, 210, 190, 30) if self.editor._night else QColor(0, 0, 0, 24), 1))
        border_x = self._rail_w - 1 if self.editor._rail_side == "left" else 0
        p.drawLine(border_x, 0, border_x, self.height())

        lay = self.editor.layout
        if lay is None or not self._page_count():
            p.end()
            return

        dpr = self.devicePixelRatioF()
        scale = self._thumb_w / PAGE_W
        pm = render_paper(
            self.editor.doc.paper,
            self.editor.font_px,
            lay.pitch,
            lay.baseline0,
            lay.lines_per_page,
            dpr * scale,
            night=self.editor._night,
            vertical=lay.vertical,
            column_pitch=lay.column_pitch,
            char_step=lay.char_step,
            columns_per_page=lay.columns_per_page,
        )

        p.save()
        p.setClipRect(QRectF(0, self.TOP - 4, self._rail_w, self.height() - self.TOP + 4))
        for i in range(self._page_count()):
            rect = self._thumb_rect(i)
            if rect.bottom() < self.TOP - 20 or rect.top() > self.height():
                continue
            self._paint_thumb(p, i, rect, pm, scale)
        p.restore()
        p.end()

    def _paint_thumb(self, p: QPainter, i: int, rect: QRectF, pm, scale: float) -> None:
        current = i == self.editor._page_shown
        hover = i == self._hover
        empty = self._page_is_empty(i)
        reading = bool(getattr(self.editor, "_reading_mode", False))

        # 纸影
        for spread, alpha in ((3.0, 14), (1.0, 24)):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(20, 15, 8, alpha))
            p.drawRoundedRect(rect.adjusted(-spread + 1, -spread + 3, spread + 1, spread + 3), 2.5, 2.5)

        p.save()
        p.translate(rect.topLeft())
        p.scale(scale, scale)
        if empty:
            p.setOpacity(0.45)
        p.drawPixmap(QPointF(0, 0), pm)
        # 文字行迹（缩略图上以细条呈现）
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(28, 28, 34, 120 if current else 100))
        page = self.editor.layout.page(i)
        fpx = self.editor.font_px
        vertical = bool(getattr(self.editor.layout, "vertical", False))
        for line in page.lines:
            if not line.glyphs:
                continue
            if vertical:
                x = line.glyphs[0].x + fpx * 0.18
                bar_w = max(1.5, fpx * 0.45)
                y0 = line.glyphs[0].y - fpx * 0.66
                y1 = line.glyphs[-1].y + fpx * 0.40
                p.drawRoundedRect(
                    QRectF(x, y0, bar_w, max(2.0, y1 - y0)),
                    bar_w * 0.22,
                    bar_w * 0.22,
                )
            else:
                bar_y = line.y - fpx * 0.66
                bar_h = max(1.5, fpx * 0.52)
                p.drawRoundedRect(
                    QRectF(MARGIN_LEFT, bar_y, max(2.0, line.width), bar_h),
                    bar_h * 0.22,
                    bar_h * 0.22,
                )
        p.setOpacity(1.0)
        p.restore()

        if empty:
            if current:
                pen = QPen(QColor(138, 101, 68, 150), 1.2)
            elif hover:
                pen = QPen(QColor(255, 255, 255, 150), 1.0)
            else:
                pen = QPen(QColor(0, 0, 0, 34), 0.9)
            pen.setStyle(Qt.PenStyle.DashLine)
            p.setPen(pen)
        elif current:
            p.setPen(QPen(QColor(138, 101, 68, 210), 1.7))
        elif hover:
            p.setPen(QPen(QColor(255, 255, 255, 190), 1.2))
        else:
            p.setPen(QPen(QColor(0, 0, 0, 38), 1.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(rect.adjusted(-0.5, -0.5, 0.5, 0.5), 2.0, 2.0)

        f = ui_font(9)
        p.setFont(f)
        if self.editor._night:
            p.setPen(QColor("#D8D0C0") if current else QColor("#918A7C"))
        else:
            p.setPen(QColor(INK_SOFT) if current else QColor(MUTED))
        num_rect = QRectF(rect.left(), rect.bottom() + 2, rect.width(), self.NUM_H)
        p.drawText(num_rect, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, str(i + 1))

        # hover 时右上角删除按钮
        if hover and not reading:
            dr = self._delete_button_rect(i)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(120, 46, 38, 210))
            p.drawEllipse(dr)
            p.setPen(QPen(QColor(255, 255, 255, 235), 1.3))
            p.drawLine(
                QPointF(dr.center().x() - 3.2, dr.center().y() - 3.2),
                QPointF(dr.center().x() + 3.2, dr.center().y() + 3.2),
            )
            p.drawLine(
                QPointF(dr.center().x() - 3.2, dr.center().y() + 3.2),
                QPointF(dr.center().x() + 3.2, dr.center().y() - 3.2),
            )

    # ------------------------------------------------------------------
    def wheelEvent(self, event):
        self._scroll -= event.angleDelta().y() / 120.0 * 56.0
        self._scroll = max(0.0, min(self._max_scroll(), self._scroll))
        self.update()

    def mouseMoveEvent(self, event):
        idx = self._index_at(event.position().y())
        if idx != self._hover:
            self._hover = idx
            self.setCursor(
                Qt.CursorShape.PointingHandCursor
                if idx >= 0
                else Qt.CursorShape.ArrowCursor
            )
            self.update()

    def enterEvent(self, event):
        self.hover_changed.emit(True)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover = -1
        self.hover_changed.emit(False)
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        idx = self._index_at(event.position().y())
        if idx < 0:
            return
        if not getattr(self.editor, "_reading_mode", False):
            if self._delete_button_rect(idx).contains(event.position()):
                self.page_delete_requested.emit(idx)
                return
        self.page_clicked.emit(idx)
        self.editor.setFocus()

    def contextMenuEvent(self, event):
        idx = self._index_at(event.position().y())
        if idx < 0:
            return
        if getattr(self.editor, "_reading_mode", False):
            return
        menu = QMenu(self)
        menu.setStyleSheet(MENU_QSS)
        menu.addAction("删除本页", lambda: self.page_delete_requested.emit(idx))
        menu.addAction("复制本页", lambda: self.page_copy_requested.emit(idx))
        menu.addSeparator()
        menu.addAction(
            "在本页之后插入空白页",
            lambda: self.page_insert_requested.emit(idx, False),
        )
        menu.addAction(
            "在本页之前插入空白页",
            lambda: self.page_insert_requested.emit(idx, True),
        )
        menu.exec(event.globalPos())

    def resizeEvent(self, event):
        self._scroll = max(0.0, min(self._max_scroll(), self._scroll))
        self._ensure_visible()
        super().resizeEvent(event)
