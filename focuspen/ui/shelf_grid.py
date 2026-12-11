"""书架的主体：封面网格 / 列表，两种视图共用一套卡片数据。"""
from __future__ import annotations

from dataclasses import dataclass, field

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import QWidget

from .fonts import BOOK
from .paper import paper_spec
from .theme import ACCENT, INK, INK_SOFT, MUTED, pxs, ui_font

GRID_MIN_W = 200
GRID_GAP = 20
LIST_H = 78
LIST_GAP = 12
CARD_RATIO = 1.34

TAG_FG = QColor("#9C3F30")
TAG_BG = QColor(158, 63, 48, 20)
SELECT = QColor("#A5763F")


@dataclass
class ShelfItem:
    key: str
    title: str
    snippet: str = ""
    tags: list[str] = field(default_factory=list)
    pages: int = 1
    meta: str = ""
    paper: str = "ruled"
    font: str = "wenkai"
    pinned: bool = False
    trash: bool = False
    subtitle: str = ""


def _elide(text: str, fm: QFontMetrics, width: float) -> str:
    return fm.elidedText(text or "", Qt.TextElideMode.ElideRight, max(20, int(width)))


def _wrap(text: str, fm: QFontMetrics, width: float, max_lines: int) -> list[str]:
    """按像素宽度折行，最多 max_lines 行，末行省略。"""
    text = " ".join((text or "").split())
    if not text:
        return []
    lines: list[str] = []
    line = ""
    for ch in text:
        candidate = line + ch
        if fm.horizontalAdvance(candidate) <= width:
            line = candidate
            continue
        if line:
            lines.append(line)
            if len(lines) >= max_lines:
                break
            line = ch
        else:
            lines.append(ch)
            if len(lines) >= max_lines:
                break
            line = ""
    else:
        if line and len(lines) < max_lines:
            lines.append(line)
    if not lines:
        lines = [text[:1]]
    if len(lines) >= max_lines and fm.horizontalAdvance("".join(lines)) < fm.horizontalAdvance(text):
        lines[-1] = fm.elidedText(
            text[len("".join(lines[:-1])):],
            Qt.TextElideMode.ElideRight,
            int(width),
        )
    return lines


class NotebookGrid(QWidget):
    open_requested = Signal(str)
    menu_requested = Signal(str, QPoint)
    selection_changed = Signal()
    drag_moved = Signal(QPoint)
    drag_released = Signal(QPoint, list, int)
    rename_requested = Signal()
    delete_requested = Signal()
    blank_clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, False)
        self.items: list[ShelfItem] = []
        self.view_mode = "grid"
        self.manual_mode = False
        self.trash_mode = False
        self.empty_title = "还没有本子"
        self.empty_hint = "按 N 开始第一本"
        self._scroll = 0.0
        self._selected: set[str] = set()
        self._anchor: str | None = None
        self._hover: str | None = None
        self._press_pos = QPointF()
        self._drag_active = False
        self._drag_keys: list[str] = []
        self._drag_pos = QPointF()
        self._drop_index = -1

    # ------------------------------------------------------------------
    def set_items(self, items: list[ShelfItem], keep_selection: bool = True) -> None:
        keys = {it.key for it in items}
        if keep_selection:
            self._selected &= keys
        else:
            self._selected = set()
        if self._anchor not in keys:
            self._anchor = items[0].key if items else None
        if not self._selected and self._anchor and not self.trash_mode:
            self._selected = {self._anchor}
        self.items = list(items)
        self._hover = None
        self._drag_active = False
        self._drop_index = -1
        self._clamp_scroll()
        self.update()

    def set_view(self, mode: str) -> None:
        self.view_mode = "list" if mode == "list" else "grid"
        self._scroll = 0.0
        self.update()

    def reset_scroll(self) -> None:
        self._scroll = 0.0
        self.update()

    def set_empty(self, title: str, hint: str) -> None:
        self.empty_title = title
        self.empty_hint = hint

    def selected_keys(self) -> list[str]:
        return [it.key for it in self.items if it.key in self._selected]

    def primary_key(self) -> str | None:
        if self._anchor in {it.key for it in self.items}:
            return self._anchor
        sel = self.selected_keys()
        return sel[0] if sel else None

    def select_only(self, key: str | None) -> None:
        self._selected = {key} if key else set()
        self._anchor = key
        self.update()
        self.selection_changed.emit()

    def clear_selection(self) -> None:
        if self._selected:
            self._selected.clear()
            self.update()
            self.selection_changed.emit()

    # ------------------------------------------------------------------
    def _columns(self) -> int:
        if self.view_mode == "list":
            return 1
        gap = GRID_GAP
        return max(1, int((self.width() + gap) // (GRID_MIN_W + gap)))

    def _card_size(self) -> tuple[float, float, float]:
        if self.view_mode == "list":
            return max(120.0, self.width()), LIST_H, LIST_GAP
        cols = self._columns()
        gap = GRID_GAP
        w = max(120.0, (self.width() - gap * (cols - 1)) / cols)
        return w, w * CARD_RATIO, gap

    def _rects(self) -> dict[str, QRectF]:
        if not self.items:
            return {}
        cols = self._columns()
        w, h, gap = self._card_size()
        out: dict[str, QRectF] = {}
        for i, item in enumerate(self.items):
            row, col = divmod(i, cols)
            x = col * (w + gap)
            y = row * (h + gap) - self._scroll
            out[item.key] = QRectF(x, y, w, h)
        return out

    def _content_height(self) -> float:
        if not self.items:
            return 0.0
        cols = self._columns()
        rows = (len(self.items) + cols - 1) // cols
        _, h, gap = self._card_size()
        return rows * h + max(0, rows - 1) * gap

    def _max_scroll(self) -> float:
        return max(0.0, self._content_height() - self.height())

    def _clamp_scroll(self) -> None:
        self._scroll = max(0.0, min(self._max_scroll(), self._scroll))

    def _item_at(self, pos: QPointF) -> str | None:
        for key, r in self._rects().items():
            if r.contains(pos):
                return key
        return None

    def _index_at(self, pos: QPointF) -> int:
        rects = self._rects()
        for i, item in enumerate(self.items):
            r = rects.get(item.key)
            if r and r.adjusted(-6, -6, 6, 6).contains(pos):
                return i
        return -1

    # ------------------------------------------------------------------
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        if not self.items:
            self._paint_empty(p)
            p.end()
            return

        rects = self._rects()
        drag_set = set(self._drag_keys) if self._drag_active else set()
        for item in self.items:
            r = rects.get(item.key)
            if r is None or r.bottom() < -10 or r.top() > self.height() + 10:
                continue
            self._paint_item(
                p,
                item,
                r,
                hover=item.key == self._hover and not self._drag_active,
                selected=item.key in self._selected,
                dragging=item.key in drag_set,
            )
        if self._drag_active and self.manual_mode and self._drop_index >= 0:
            self._paint_drop_line(p, rects)
        p.end()

    def _paint_empty(self, p: QPainter) -> None:
        p.setFont(BOOK.make_font("wenkai", 22))
        p.setPen(QColor(90, 84, 74, 190))
        p.drawText(
            QRectF(0, self.height() * 0.36, self.width(), 40),
            Qt.AlignmentFlag.AlignCenter,
            self.empty_title,
        )
        p.setFont(ui_font(12))
        p.setPen(QColor(120, 112, 100, 190))
        p.drawText(
            QRectF(0, self.height() * 0.36 + 42, self.width(), 30),
            Qt.AlignmentFlag.AlignCenter,
            self.empty_hint,
        )

    def _paint_item(self, p, item: ShelfItem, r: QRectF, hover, selected, dragging) -> None:
        if self.view_mode == "list":
            self._paint_row(p, item, r, hover, selected, dragging)
        else:
            self._paint_card(p, item, r, hover, selected, dragging)

    # ------------------------------------------------------------------
    def _paint_card(self, p: QPainter, item: ShelfItem, r: QRectF, hover, selected, dragging) -> None:
        p.save()
        if dragging:
            p.setOpacity(0.42)
        rr = QRectF(r)
        if hover:
            rr.translate(0, -2.0)

        for spread, alpha in ((12, 12), (5, 20), (1, 30)):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(25, 18, 8, alpha + (8 if hover else 0)))
            p.drawRoundedRect(rr.adjusted(-spread, -spread + 8, spread, spread + 8), 6, 6)

        spec = paper_spec(item.paper)
        path = QPainterPath()
        path.addRoundedRect(rr, 4, 4)
        p.setClipPath(path)
        p.fillRect(rr, QColor(spec.base))
        self._paint_paper_texture(p, rr, spec)
        # 装订阴影
        g = QLinearGradient(rr.left(), 0, rr.left() + 18, 0)
        g.setColorAt(0.0, QColor(70, 55, 35, 40))
        g.setColorAt(0.5, QColor(70, 55, 35, 12))
        g.setColorAt(1.0, QColor(70, 55, 35, 0))
        p.fillRect(QRectF(rr.left(), rr.top(), 18, rr.height()), g)
        p.setClipping(False)

        p.setPen(QPen(QColor(0, 0, 0, 28), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(rr.adjusted(0.5, 0.5, -0.5, -0.5), 4, 4)
        if selected:
            p.setPen(QPen(SELECT, 2.2))
            p.drawRoundedRect(rr.adjusted(1.2, 1.2, -1.2, -1.2), 4, 4)

        pad = 18.0
        inner_w = rr.width() - pad * 2
        y = rr.top() + 24

        title_font = BOOK.make_font(item.font, 19)
        p.setFont(title_font)
        p.setPen(QColor(INK))
        fm = QFontMetrics(title_font)
        lines = _wrap(item.title or "未命名", fm, inner_w, 2)
        for line in lines:
            p.drawText(QPointF(rr.left() + pad, y), line)
            y += fm.height() + 2
        y += 6

        if item.trash and item.subtitle:
            sfont = ui_font(10)
            p.setFont(sfont)
            p.setPen(QColor(MUTED))
            fm2 = QFontMetrics(sfont)
            p.drawText(
                QPointF(rr.left() + pad, y),
                _elide(f"原位置 · {item.subtitle}", fm2, inner_w),
            )
            y += fm2.height() + 4

        if item.snippet:
            sfont = ui_font(11)
            p.setFont(sfont)
            p.setPen(QColor(120, 112, 100, 210))
            sfm = QFontMetrics(sfont)
            for line in _wrap(item.snippet, sfm, inner_w, 2):
                p.drawText(QPointF(rr.left() + pad, y), line)
                y += sfm.height() + 1

        tag_h = pxs(17)
        tag_y = rr.bottom() - pxs(12) - tag_h
        if item.trash:
            self._paint_tag(p, "回收站", rr.left() + pad, tag_y, accent=True)

        # 标签
        tag_x = rr.left() + pad
        max_tags = 2 if rr.width() < 230 else 3
        shown = item.tags[:max_tags]
        if item.trash:
            tag_x += self._tag_width("回收站") + 6
            shown = item.tags[: max_tags - 1]
        for tag in shown:
            w = self._paint_tag(p, tag, tag_x, tag_y)
            tag_x += w + 5
            if tag_x > rr.right() - 26:
                break

        # 右下：页数 / 日期（按元素各自缩放，保持底部同一带）
        meta_w = pxs(120)
        meta_h = pxs(14)
        pages_w = pxs(60)
        pages_h = pxs(16)
        meta_top = rr.bottom() - pxs(22)
        pages_top = rr.bottom() - pxs(38)
        p.setFont(ui_font(10))
        p.setPen(QColor(MUTED))
        p.drawText(
            QRectF(rr.right() - pad - pages_w, pages_top, pages_w, pages_h),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            f"{item.pages} 页",
        )
        meta = item.meta
        if item.subtitle and not item.trash:
            meta = f"{item.subtitle} · {meta}" if meta else item.subtitle
        if meta:
            p.setFont(ui_font(9))
            p.setPen(QColor(140, 132, 120, 200))
            fm3 = QFontMetrics(p.font())
            p.drawText(
                QRectF(rr.right() - pad - meta_w, meta_top, meta_w, meta_h),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                _elide(meta, fm3, meta_w),
            )

        if item.pinned:
            self._paint_pin(p, rr)

        p.restore()

    def _paint_paper_texture(self, p: QPainter, rr: QRectF, spec) -> None:
        """卡片上的极淡格线，保留纸张的性格。"""
        if spec.kind == "ruled":
            p.setPen(QPen(QColor(*spec.rule), 0.7))
            y = rr.top() + 54
            while y < rr.bottom() - 48:
                p.drawLine(QPointF(rr.left() + 12, y), QPointF(rr.right() - 12, y))
                y += 22
        elif spec.kind == "grid":
            p.setPen(QPen(QColor(*spec.rule), 0.55))
            x = rr.left() + 12
            while x < rr.right() - 8:
                p.drawLine(QPointF(x, rr.top() + 10), QPointF(x, rr.bottom() - 10))
                x += 18
            y = rr.top() + 24
            while y < rr.bottom() - 10:
                p.drawLine(QPointF(rr.left() + 8, y), QPointF(rr.right() - 8, y))
                y += 18
        if spec.margin is not None:
            p.setPen(QPen(QColor(*spec.margin), 0.9))
            x = rr.left() + 34
            p.drawLine(QPointF(x, rr.top() + 12), QPointF(x, rr.bottom() - 14))

    def _paint_tag(self, p: QPainter, text: str, x: float, y: float, accent: bool = False) -> float:
        f = ui_font(9)
        p.setFont(f)
        fm = QFontMetrics(f)
        w = min(pxs(96), fm.horizontalAdvance(text) + pxs(12))
        h = pxs(17)
        rect = QRectF(x, y + pxs(17) - h, w, h)
        p.setPen(QPen(TAG_FG if not accent else QColor(140, 62, 52, 230), 0.8))
        p.setBrush(TAG_BG if not accent else QColor(140, 62, 52, 22))
        p.drawRoundedRect(rect, 4, 4)
        p.setPen(TAG_FG)
        p.drawText(
            rect.adjusted(pxs(5), 0, -pxs(5), 0),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            _elide(text, fm, w - pxs(10)),
        )
        return w

    def _tag_width(self, text: str) -> float:
        fm = QFontMetrics(ui_font(9))
        return min(pxs(96), fm.horizontalAdvance(text) + pxs(12))

    def _paint_pin(self, p: QPainter, rr: QRectF) -> None:
        rect = QRectF(rr.right() - 34, rr.top() + 12, 20, 20)
        p.setPen(QPen(QColor(150, 70, 58, 200), 1.0))
        p.setBrush(QColor(150, 70, 58, 16))
        p.drawRoundedRect(rect, 3, 3)
        p.setFont(ui_font(9))
        p.setPen(QColor(140, 58, 48, 235))
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, "顶")

    # ------------------------------------------------------------------
    def _paint_row(self, p: QPainter, item: ShelfItem, r: QRectF, hover, selected, dragging) -> None:
        p.save()
        if dragging:
            p.setOpacity(0.42)
        rr = QRectF(r)
        if hover:
            rr.translate(0, -1.0)
        for spread, alpha in ((10, 10), (4, 16), (1, 22)):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(25, 18, 8, alpha + (6 if hover else 0)))
            p.drawRoundedRect(rr.adjusted(-spread, -spread + 5, spread, spread + 5), 5, 5)
        p.setBrush(QColor(paper_spec(item.paper).base))
        p.setPen(QPen(QColor(0, 0, 0, 22), 1))
        p.drawRoundedRect(rr, 4, 4)
        if selected:
            p.setPen(QPen(SELECT, 2.0))
            p.drawRoundedRect(rr.adjusted(1, 1, -1, -1), 4, 4)
            p.setPen(QPen(SELECT, 2.2))
            p.drawLine(
                QPointF(rr.left() + 9, rr.top() + 16),
                QPointF(rr.left() + 9, rr.bottom() - 16),
            )

        title_font = BOOK.make_font(item.font, 19)
        p.setFont(title_font)
        p.setPen(QColor(INK))
        fm = QFontMetrics(title_font)
        p.drawText(
            QPointF(rr.left() + 26, rr.top() + 34),
            _elide(item.title or "未命名", fm, rr.width() - 250),
        )

        p.setFont(ui_font(10))
        p.setPen(QColor(MUTED))
        meta = item.meta or ""
        if item.subtitle:
            meta = f"{item.subtitle} · {meta}" if meta else item.subtitle
        p.drawText(
            QPointF(rr.left() + 27, rr.top() + 56),
            _elide(meta, QFontMetrics(p.font()), max(90, rr.width() - 380)),
        )

        tag_x = rr.left() + 300
        for tag in item.tags[:4]:
            w = self._paint_tag(p, tag, tag_x, rr.top() + 30)
            tag_x += w + 5
            if tag_x > rr.right() - 110:
                break

        p.setFont(ui_font(10))
        p.setPen(QColor(MUTED))
        p.drawText(
            QRectF(rr.right() - 96, rr.top() + 28, 78, 20),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            f"{item.pages} 页",
        )
        if item.pinned:
            self._paint_pin(p, rr)
        p.restore()

    def _paint_drop_line(self, p: QPainter, rects: dict[str, QRectF]) -> None:
        idx = max(0, min(self._drop_index, len(self.items)))
        if self.view_mode == "list":
            if idx < len(self.items):
                y = rects[self.items[idx].key].top() - LIST_GAP / 2
            else:
                y = rects[self.items[-1].key].bottom() + LIST_GAP / 2
            p.setPen(QPen(QColor(ACCENT), 2.0))
            p.drawLine(QPointF(4, y), QPointF(self.width() - 4, y))
            return
        cols = self._columns()
        if idx < len(self.items):
            r = rects[self.items[idx].key]
            p.setPen(QPen(QColor(ACCENT), 2.0))
            p.drawLine(QPointF(r.left() - 6, r.top()), QPointF(r.left() - 6, r.bottom()))
        elif self.items:
            last = rects[self.items[-1].key]
            p.setPen(QPen(QColor(ACCENT), 2.0))
            p.drawLine(
                QPointF(last.right() + 6, last.top()),
                QPointF(last.right() + 6, last.bottom()),
            )

    # ------------------------------------------------------------------
    def resizeEvent(self, event):
        self._clamp_scroll()
        super().resizeEvent(event)

    def wheelEvent(self, event):
        step = event.angleDelta().y() / 120.0
        if step:
            self._scroll -= step * (90.0 if self.view_mode == "grid" else 64.0)
            self._clamp_scroll()
            self.update()
        event.accept()

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        pos = event.position()
        key = self._item_at(pos)
        if key is None:
            if not (event.modifiers() & Qt.KeyboardModifier.ControlModifier):
                self.clear_selection()
            self.blank_clicked.emit()
            return
        mods = event.modifiers()
        if mods & Qt.KeyboardModifier.ShiftModifier and self._anchor in self._keys():
            self._select_range(self._anchor, key)
        elif mods & Qt.KeyboardModifier.ControlModifier:
            if key in self._selected:
                self._selected.discard(key)
            else:
                self._selected.add(key)
            self._anchor = key
        else:
            if self._selected != {key}:
                self._selected = {key}
            self._anchor = key
        self._press_pos = pos
        self._drag_active = False
        self._drag_keys = [it.key for it in self.items if it.key in self._selected]
        self._drop_index = -1
        self.update()
        self.selection_changed.emit()

    def mouseMoveEvent(self, event):
        pos = event.position()
        key = self._item_at(pos)
        changed = key != self._hover
        self._hover = key
        if key is not None and not self._drag_active:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        elif not self._drag_active:
            self.setCursor(Qt.CursorShape.ArrowCursor)

        if event.buttons() & Qt.MouseButton.LeftButton and self._drag_keys:
            if not self._drag_active:
                if (pos - self._press_pos).manhattanLength() > 8:
                    self._drag_active = True
                    self.setCursor(Qt.CursorShape.ClosedHandCursor)
            if self._drag_active:
                self._drag_pos = pos
                if self.manual_mode and self.rect().contains(pos.toPoint()):
                    self._drop_index = self._insertion_index(pos)
                else:
                    self._drop_index = -1
                self.drag_moved.emit(self.mapToGlobal(pos.toPoint()))
                changed = True
        if changed:
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        if self._drag_active:
            global_pos = self.mapToGlobal(event.position().toPoint())
            keys = list(self._drag_keys)
            index = self._drop_index
            self._drag_active = False
            self._drag_keys = []
            self._drop_index = -1
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.update()
            self.drag_released.emit(global_pos, keys, index)
        else:
            self._drag_active = False
            self._drag_keys = []

    def mouseDoubleClickEvent(self, event):
        key = self._item_at(event.position())
        if key:
            self._selected = {key}
            self._anchor = key
            self.update()
            self.open_requested.emit(key)

    def contextMenuEvent(self, event):
        key = self._item_at(QPointF(event.pos()))
        if key is None and not self._selected:
            return
        if key is None:
            key = self.primary_key()
        if key is None:
            return
        if key not in self._selected:
            self._selected = {key}
            self._anchor = key
            self.update()
            self.selection_changed.emit()
        self.menu_requested.emit(key, event.globalPos())

    def keyPressEvent(self, event):
        key = event.key()
        ctrl = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
        shift = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        if key == Qt.Key.Key_A and ctrl:
            self._selected = set(self._keys())
            self.update()
            self.selection_changed.emit()
            return
        if key == Qt.Key.Key_Escape:
            self.clear_selection()
            return
        if key == Qt.Key.Key_F2:
            self.rename_requested.emit()
            return
        if key == Qt.Key.Key_Delete:
            self.delete_requested.emit()
            return
        if not self.items:
            return
        if key in (
            Qt.Key.Key_Left,
            Qt.Key.Key_Right,
            Qt.Key.Key_Up,
            Qt.Key.Key_Down,
        ):
            self._move_selection(key, shift)
            return
        if key == Qt.Key.Key_Home:
            self._select_index(0, shift)
            return
        if key == Qt.Key.Key_End:
            self._select_index(len(self.items) - 1, shift)
            return
        if key == Qt.Key.Key_PageUp:
            self._select_index(max(0, self._current_index() - self._page_step()), shift)
            return
        if key == Qt.Key.Key_PageDown:
            self._select_index(
                min(len(self.items) - 1, self._current_index() + self._page_step()), shift
            )
            return
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            primary = self.primary_key()
            if primary:
                self.open_requested.emit(primary)
            return
        super().keyPressEvent(event)

    def _keys(self) -> set[str]:
        return {it.key for it in self.items}

    def _current_index(self) -> int:
        key = self.primary_key()
        for i, it in enumerate(self.items):
            if it.key == key:
                return i
        return 0

    def _page_step(self) -> int:
        if self.view_mode == "list":
            return max(1, int(self.height() // (LIST_H + LIST_GAP)))
        cols = self._columns()
        _, h, gap = self._card_size()
        rows = max(1, int(self.height() // (h + gap)))
        return cols * rows

    def _select_index(self, index: int, extend: bool) -> None:
        if not self.items:
            return
        index = max(0, min(index, len(self.items) - 1))
        key = self.items[index].key
        if extend and self._anchor in self._keys():
            self._select_range(self._anchor, key)
        else:
            self._selected = {key}
            self._anchor = key
        self._ensure_visible(index)
        self.update()
        self.selection_changed.emit()

    def _move_selection(self, key, extend: bool) -> None:
        i = self._current_index()
        if self.view_mode == "list":
            if key == Qt.Key.Key_Up:
                i -= 1
            elif key == Qt.Key.Key_Down:
                i += 1
        else:
            cols = self._columns()
            if key == Qt.Key.Key_Left:
                i -= 1
            elif key == Qt.Key.Key_Right:
                i += 1
            elif key == Qt.Key.Key_Up:
                i -= cols
            elif key == Qt.Key.Key_Down:
                i += cols
        self._select_index(i, extend)

    def _select_range(self, a: str, b: str) -> None:
        keys = [it.key for it in self.items]
        if a not in keys or b not in keys:
            self._selected = {b}
            self._anchor = b
            return
        i, j = keys.index(a), keys.index(b)
        lo, hi = min(i, j), max(i, j)
        self._selected = set(keys[lo : hi + 1])
        # 锚点保持不动，方便继续 Shift 扩选
        self.update()
        self.selection_changed.emit()

    def _ensure_visible(self, index: int) -> None:
        rect = self._rects().get(self.items[index].key)
        if rect is None:
            return
        if rect.top() < 0:
            self._scroll += rect.top()
        elif rect.bottom() > self.height():
            self._scroll += rect.bottom() - self.height()
        self._clamp_scroll()

    def _insertion_index(self, pos: QPointF) -> int:
        rects = self._rects()
        best = 0
        best_dist = None
        last_bottom = None
        for i, item in enumerate(self.items):
            r = rects.get(item.key)
            if r is None:
                continue
            last_bottom = r.bottom()
            if pos.y() < r.top():
                return i
            if pos.y() > r.bottom():
                continue
            dist = abs(pos.x() - r.center().x())
            if best_dist is None or dist < best_dist:
                best_dist = dist
                best = i + (1 if pos.x() > r.center().x() else 0)
        if last_bottom is not None and pos.y() > last_bottom:
            return len(self.items)
        return min(best, len(self.items))
