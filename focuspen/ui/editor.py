"""写作界面：一张纸、一支笔、逐字显现。"""
from __future__ import annotations

import math
import time
from collections import OrderedDict, deque
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import (
    QEvent,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRect,
    QRectF,
    Qt,
    QTimer,
    QEasingCurve,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QCursor,
    QFont,
    QGuiApplication,
    QLinearGradient,
    QPainter,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PySide6.QtWidgets import QApplication, QFileDialog, QMenu, QWidget

from ..config import (
    FONT_CHOICE_NAMES,
    FONT_SIZE_NAMES,
    FONT_SIZES,
    MARGIN_BOTTOM,
    MARGIN_LEFT,
    MARGIN_RIGHT,
    PAGE_H,
    PAGE_W,
    PAPER_NAMES,
    page_number_text,
)
from ..core.layout import Layout, LayoutEngine
from ..core.model import PenDocument
from ..core.storage import safe_filename, save as save_document
from ..core.strokes import STROKES
from ..core.undo import UndoStack
from .audio import AmbientPlayer
from .chrome import ChromeBar, FontPicker, PaperPicker, Toast
from .find_bar import FindBar
from .fonts import BOOK
from .glyph_cache import GlyphCache
from .ink import (
    brush_radius,
    point_at,
    reveal_clip,
    reveal_clip_strokes,
    reveal_points,
    tangent_deg,
)
from .page_rail import MENU_QSS, PageRail
from .paper import PAPERS, render_paper
from .pen import draw_pen


def ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def bezier(a: QPointF, c: QPointF, b: QPointF, t: float) -> QPointF:
    u = 1.0 - t
    return QPointF(
        u * u * a.x() + 2 * u * t * c.x() + t * t * b.x(),
        u * u * a.y() + 2 * u * t * c.y() + t * t * b.y(),
    )


@dataclass
class _Pending:
    kind: str = "char"          # char / move
    index: int = -1
    ch: str = ""
    x: float = 0.0
    y: float = 0.0
    advance: float = 0.0
    target: QPointF = field(default_factory=QPointF)
    points: list[QPointF] = field(default_factory=list)
    phase: str = "move"
    t0: float = 0.0
    move_from: QPointF = field(default_factory=QPointF)
    move_to: QPointF = field(default_factory=QPointF)
    ctrl: QPointF = field(default_factory=QPointF)
    move_dur: float = 0.12
    write_dur: float = 0.13
    reveal: float = 0.0
    strokes: list[list[QPointF]] = field(default_factory=list)
    stroke_i: int = 0


@dataclass
class _Ghost:
    ch: str
    x: float
    y: float
    advance: float
    page: int
    points: list[QPointF]
    t0: float
    dur: float = 0.15


@dataclass
class _Rest:
    a: QPointF
    b: QPointF
    t0: float
    dur: float


class EditorWidget(QWidget):
    shelf_requested = Signal()
    new_requested = Signal()
    document_saved = Signal(object)
    preview_visibility_changed = Signal(bool)
    settings_requested = Signal()

    def __init__(self, parent=None, settings=None):
        super().__init__(parent)
        from ..settings import Settings

        self.settings = settings if settings is not None else Settings()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_InputMethodEnabled, True)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)

        self.doc: PenDocument | None = None
        self.text: str = ""
        self.caret: int = 0
        self.font_px: float = 24.0
        self.font: QFont = BOOK.make_font("wenkai", 24)
        self._font_key = "wenkai"
        self._glyph_key = BOOK.cache_key("wenkai")
        self._engine_key: tuple | None = None
        self.engine: LayoutEngine | None = None
        self.layout: Layout | None = None

        self.undo = UndoStack()
        self.glyph_cache = GlyphCache()

        self._queue: deque[_Pending] = deque()
        self._cur: _Pending | None = None
        self._ghost: _Ghost | None = None
        self._rest: _Rest | None = None
        self._pen_pos = QPointF(MARGIN_LEFT, 120)
        self._pen_alpha = 0.0
        self._pen_target = 1.0
        self._page_shown = 0
        self._view_page: int | None = None
        self._preview_enabled = bool(self.settings.get("preview_visible", True))
        self._preview_mode = str(self.settings.get("preview_mode", "auto"))
        self._writing_mode = "horizontal"
        self._peek_shown = False
        self._rail_manual = False
        self._rail_hovered = False
        self._peek_anim: QPropertyAnimation | None = None
        self._view_mode = str(self.settings.get("view_mode", "scroll"))
        self._page_fit = str(self.settings.get("page_fit", "window"))
        self._rail_side = str(self.settings.get("rail_side", "left"))
        self._night = bool(self.settings.get("night", False))
        self._typewriter = bool(self.settings.get("typewriter", False))
        self._focus_mode = bool(self.settings.get("focus_mode", False))
        self._focus_page: int | None = None
        self._reading_mode = False
        self._pen_angle = int(self.settings.get("pen.angle", 38))
        self._pen_direction = str(self.settings.get("pen.direction", "right"))
        self._pen_kind = str(self.settings.get("pen.type", "fountain"))
        self._ink = str(self.settings.get("pen.ink", "black"))
        self._pen_trajectory = str(self.settings.get("pen_trajectory", "classic"))
        self._pen_rotate = bool(self.settings.get("pen_rotate", True))
        self._pen_heading = 0.0
        self._scroll = 0.0
        self._scroll_target = 0.0
        self._page_anim: tuple[float, int] | None = None
        self._paper_anim: float | None = None
        self._zoom = 1.0
        self._preedit = ""
        self._last_activity = time.perf_counter()
        self._last_tick = self._last_activity
        self._layer_rev = 0
        self._layer_cache: "OrderedDict[tuple, QPixmap]" = OrderedDict()
        self._anim_pm: QPixmap | None = None
        self._sel_anchor: int | None = None
        self._sel_focus: int | None = None
        self._selecting = False

        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)

        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(800)
        self._save_timer.timeout.connect(self.save_now)

        self._idle_timer = QTimer(self)
        self._idle_timer.setSingleShot(True)
        self._idle_timer.timeout.connect(self._maybe_fade_pen)

        self._peek_timer = QTimer(self)
        self._peek_timer.setSingleShot(True)
        self._peek_timer.setInterval(320)
        self._peek_timer.timeout.connect(self._hide_peek)

        self.rail = PageRail(self)
        self.rail.page_clicked.connect(self.goto_page)
        self.rail.page_delete_requested.connect(self.request_delete_page)
        self.rail.page_copy_requested.connect(self.copy_page)
        self.rail.page_insert_requested.connect(self.insert_blank_page)
        self.rail.hover_changed.connect(self._rail_hover_changed)
        self.rail.setVisible(False)
        self._apply_rail_visibility()

        self.chrome = ChromeBar(self)
        self.chrome.hide()
        self.chrome.shelf_clicked.connect(self.shelf_requested)
        self.chrome.export_clicked.connect(self.export_pdf)
        self.chrome.paper_clicked.connect(self._toggle_paper_picker)
        self.chrome.font_clicked.connect(self._toggle_font_picker)
        self.chrome.rail_clicked.connect(self.toggle_preview)
        self.chrome.reading_clicked.connect(self.toggle_reading)
        self.chrome.settings_clicked.connect(self.settings_requested)
        self.chrome.size_clicked.connect(self.cycle_font_size)
        self.chrome.close_clicked.connect(lambda: self.window().close())
        self.chrome.minimize_clicked.connect(lambda: self.window().showMinimized())
        self.chrome.maximize_clicked.connect(self._toggle_maximize)
        self.chrome.title_changed.connect(self._rename)

        self.picker = PaperPicker(self)
        self.picker.paper_selected.connect(self.apply_paper)

        self.font_picker = FontPicker(self)
        self.font_picker.font_selected.connect(self.apply_font)

        self.toast = Toast(self)
        self._dot_cursor = self._make_dot_cursor()
        self.audio = AmbientPlayer()

        self.find_bar = FindBar(self)
        self.find_bar.query_changed.connect(self._on_find_query)
        self.find_bar.case_changed.connect(self._on_find_query)
        self.find_bar.next_requested.connect(self._find_next)
        self.find_bar.replace_requested.connect(self._replace_current)
        self.find_bar.replace_all_requested.connect(self._replace_all)
        self.find_bar.closed.connect(self._close_find)
        self.find_bar.hide()
        self._find_matches: list[tuple[int, int]] = []
        self._find_index = -1
        self._find_highlight: set[int] = set()

    def _current_ink(self) -> str:
        if self._night:
            return "#EDE6D6"
        return {
            "black": "#1C1C22",
            "blue": "#1E2A46",
            "vermilion": "#8A2B24",
            "graphite": "#4A4A4A",
        }.get(self._ink, "#1C1C22")

    def _make_dot_cursor(self) -> QCursor:
        pm = QPixmap(14, 14)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(QPen(QColor(28, 28, 34, 90), 1))
        p.setBrush(QColor(28, 28, 34, 38))
        p.drawEllipse(QPointF(7, 7), 4.6, 4.6)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(28, 28, 34, 190))
        p.drawEllipse(QPointF(7, 7), 1.8, 1.8)
        p.end()
        return QCursor(pm, 7, 7)

    # ------------------------------------------------------------------
    def load_document(self, doc: PenDocument) -> None:
        self.doc = doc
        self._writing_mode = (
            doc.writing_mode if doc.writing_mode in ("horizontal", "vertical") else "horizontal"
        )
        self.text = doc.text
        self.caret = len(self.text)
        self.undo.clear()
        self.glyph_cache.clear()
        self.glyph_cache.set_ink(self._current_ink())
        self._queue.clear()
        self._cur = None
        self._ghost = None
        self._rest = None
        self._sel_anchor = None
        self._sel_focus = None
        self._selecting = False
        self._find_matches = []
        self._find_index = -1
        self._find_highlight = set()
        self.find_bar.hide()
        self._page_shown = 0
        self._view_page = None
        self._focus_page = None
        self._reading_mode = False
        self._page_anim = None
        self._paper_anim = None
        self._zoom = 1.0
        self._scroll = 0.0
        self._scroll_target = 0.0
        self._layer_rev += 1
        self._layer_cache.clear()
        self._rebuild(force_engine=True)
        self._page_shown = self.layout.caret(self.caret)[0] if self.layout else 0
        self._pen_pos = self._caret_point()
        self._pen_alpha = 0.0
        self._pen_target = 1.0
        self._touch_activity()
        self._update_chrome()
        self.picker.set_current(doc.paper)
        self.font_picker.set_current(doc.font)
        self.rail.set_current(self._page_shown)
        self.rail.refresh()
        self._clamp_scroll()
        self._scroll_to_page(self._page_shown, animate=False)
        self._focus_page = self._page_shown if self._focus_mode else None
        self.setFocus()
        self.chrome.show_bar(animate=False)
        self.chrome.hide_later(2400)
        self._wake()
        self.update()

    def set_document_after_create(self, doc: PenDocument) -> None:
        self.load_document(doc)

    # ------------------------------------------------------------------
    def _rebuild(self, force_engine: bool = False) -> None:
        if not self.doc:
            return
        key = (self.doc.font, self.doc.font_size, self._writing_mode)
        if force_engine or key != self._engine_key:
            self.font_px = FONT_SIZES.get(self.doc.font_size, 18) * 96.0 / 72.0
            self.font = BOOK.make_font(self.doc.font, self.font_px)
            self._glyph_key = BOOK.cache_key(self.doc.font)
            self.engine = LayoutEngine(
                self.font, self.font_px, vertical=self._writing_mode == "vertical"
            )
            self._engine_key = key
        self.caret = max(0, min(self.caret, len(self.text)))
        assert self.engine is not None
        self.layout = self.engine.build(self.text, 1)
        self.doc.pages = len(self.layout.pages)
        self.doc.text = self.text
        self._layer_rev += 1
        self._layer_cache.clear()

    def _update_chrome(self) -> None:
        if not self.doc or not self.layout:
            return
        page = self._page_shown + 1
        total = max(1, len(self.layout.pages))
        self.chrome.set_info(self.doc.title, page, total)

    def _wake(self) -> None:
        if not self._timer.isActive():
            self._last_tick = time.perf_counter()
            self._timer.start()

    def _touch_activity(self) -> None:
        self._last_activity = time.perf_counter()
        self._pen_target = 1.0
        self._idle_timer.start(4000)
        self._wake()

    def _maybe_fade_pen(self) -> None:
        if self._queue or self._cur is not None:
            self._idle_timer.start(2000)
            return
        self._pen_target = 0.0
        self._wake()

    # ------------------------------------------------------------------
    def _content_rect(self) -> QRectF:
        rw = self.rail.width() if self._preview_enabled else 0
        if rw <= 0:
            return QRectF(0, 0, self.width(), self.height())
        if self._rail_side == "right":
            return QRectF(0, 0, max(1, self.width() - rw), self.height())
        return QRectF(rw, 0, max(1, self.width() - rw), self.height())

    def _page_scale(self) -> float:
        c = self._content_rect()
        pad = 26.0
        if self._view_mode == "spread":
            base = min(
                (c.width() - pad * 2 - 14.0) / 2.0 / PAGE_W,
                (c.height() - pad * 2) / PAGE_H,
            )
        elif self._view_mode == "single":
            base = min(
                (c.width() - pad * 2) / PAGE_W,
                (c.height() - pad * 2) / PAGE_H,
            )
        elif self._page_fit == "width":
            base = (c.width() - pad * 2) / PAGE_W
        else:
            base = min(
                (c.width() - pad * 2) / PAGE_W,
                (c.height() - pad * 2) / PAGE_H,
            )
        return max(0.2, base * self._zoom)

    def _find_inset(self) -> float:
        """查找条打开时，给纸张顶部让出空间，避免盖住正文。"""
        if not hasattr(self, "find_bar") or not self.find_bar.isVisible():
            return 0.0
        return max(0.0, float(self.find_bar.geometry().bottom()) + 8.0)

    def _page_rects(self) -> list[QRectF | None]:
        lay = self.layout
        n = len(lay.pages) if lay else 1
        c = self._content_rect()
        pad = 26.0
        inset = self._find_inset()
        s = self._page_scale()
        pw, ph = PAGE_W * s, PAGE_H * s
        rects: list[QRectF | None] = [None] * n

        if self._view_mode == "single":
            idx = max(0, min(self._page_shown, n - 1))
            x = c.left() + (c.width() - pw) / 2.0
            avail_h = max(1.0, c.height() - inset)
            if ph + pad * 2 <= avail_h:
                y = c.top() + inset + (avail_h - ph) / 2.0
            else:
                y = c.top() + inset + pad
            rects[idx] = QRectF(x, y, pw, ph)
            return rects

        if self._view_mode == "spread":
            gap_h, gap_v = 14.0, 26.0
            rows = (n + 1) // 2
            row_w = 2 * pw + gap_h
            x0 = c.left() + (c.width() - row_w) / 2.0
            y0 = c.top() + inset + pad
            for i in range(n):
                row, col = divmod(i, 2)
                rects[i] = QRectF(
                    x0 + col * (pw + gap_h),
                    y0 + row * (ph + gap_v),
                    pw,
                    ph,
                )
            return rects

        x0 = c.left() + (c.width() - pw) / 2.0
        y0 = c.top() + inset + pad
        gap = 26.0
        for i in range(n):
            rects[i] = QRectF(x0, y0 + i * (ph + gap), pw, ph)
        return rects

    def _canvas_height(self) -> float:
        rects = [r for r in self._page_rects() if r is not None]
        if not rects:
            return self._content_rect().height()
        return max(r.bottom() for r in rects) + 26.0

    def _max_scroll(self) -> float:
        if self._view_mode == "single":
            ph = PAGE_H * self._page_scale()
            return max(0.0, ph + 52.0 - self._content_rect().height())
        return max(0.0, self._canvas_height() - self._content_rect().height())

    def _clamp_scroll(self) -> None:
        m = self._max_scroll()
        self._scroll = max(0.0, min(m, self._scroll))
        self._scroll_target = max(0.0, min(m, self._scroll_target))

    def _page_rect(self, index: int) -> QRectF | None:
        rects = self._page_rects()
        if not (0 <= index < len(rects)) or rects[index] is None:
            return None
        return rects[index].translated(0, -self._scroll)

    def _ensure_caret_visible(self, animate: bool = True) -> None:
        if not self.layout:
            return
        page = self.layout.caret(self.caret)[0]
        if self._focus_mode and self._view_mode != "single":
            if self._focus_page == page:
                return
            self._focus_page = page
            self._scroll_to_page(page, animate=animate)
            return
        rects = self._page_rects()
        if page < 0 or page >= len(rects) or rects[page] is None:
            return
        c = self._content_rect()
        s = self._page_scale()
        caret_y = rects[page].top() + self.layout.caret(self.caret)[2] * s
        if self._typewriter:
            target = caret_y - c.top() - c.height() * 0.38
        else:
            screen_y = caret_y - self._scroll
            top_margin = c.top() + min(100.0, c.height() * 0.18)
            if self.find_bar.isVisible():
                top_margin = max(
                    top_margin, float(self.find_bar.geometry().bottom()) + 16.0
                )
            bottom_margin = c.bottom() - min(150.0, c.height() * 0.24)
            if screen_y < top_margin:
                target = self._scroll - (top_margin - screen_y)
            elif screen_y > bottom_margin:
                target = self._scroll + (screen_y - bottom_margin)
            else:
                return
        target = max(0.0, min(self._max_scroll(), target))
        if animate:
            self._scroll_target = target
            self._wake()
        else:
            self._scroll = self._scroll_target = target

    def _scroll_to_page(self, page: int, animate: bool = True) -> None:
        rects = self._page_rects()
        if not (0 <= page < len(rects)) or rects[page] is None:
            return
        c = self._content_rect()
        target = rects[page].top() - c.top() - 16.0 - self._find_inset()
        target = max(0.0, min(self._max_scroll(), target))
        if animate:
            self._scroll_target = target
            self._wake()
        else:
            self._scroll = self._scroll_target = target

    def _caret_point(self, index: int | None = None) -> QPointF:
        if not self.layout:
            return QPointF(MARGIN_LEFT, 120)
        _, x, y = self.layout.caret(self.caret if index is None else index)
        return QPointF(x, y)

    def _sync_page(self, animate: bool = True) -> None:
        if not self.layout:
            return
        if self._reading_mode:
            self._clamp_scroll()
            self._update_chrome()
            self.rail.set_current(self._page_shown)
            return
        page = self.layout.caret(self.caret)[0]
        if page != self._page_shown:
            self._page_shown = page
            self._pen_pos = self._caret_point()
            self._rest = None
            self._wake()
        self._clamp_scroll()
        self._ensure_caret_visible(animate=animate)
        self._update_chrome()
        self.rail.set_current(self._page_shown)

    def set_writing_mode(self, mode: str) -> None:
        if not self.doc or mode not in ("horizontal", "vertical"):
            return
        if mode == self._writing_mode:
            return
        self._writing_mode = mode
        self.doc.writing_mode = mode
        self._view_page = None
        self._queue.clear()
        self._cur = None
        self._ghost = None
        self._rest = None
        self._focus_page = None
        self.clear_selection()
        self._rebuild(force_engine=True)
        self.caret = max(0, min(self.caret, len(self.text)))
        page = self.layout.caret(self.caret)[0] if self.layout else 0
        self._page_shown = page
        self._scroll = 0.0
        self._scroll_target = 0.0
        self._scroll_to_page(page, animate=False)
        self._sync_page(animate=False)
        self._pen_pos = self._caret_point()
        self._touch_document()
        self.rail.refresh()
        self.show_toast("书写方向：竖排（从右往左）" if mode == "vertical" else "书写方向：横排")
        self.update()

    # ------------------------------------------------------------------
    def toggle_preview(self) -> None:
        self.picker.hide()
        self.font_picker.hide()
        shown = self._preview_enabled and (
            self._rail_manual or (self.rail.isVisible() and self._peek_shown)
        )
        if self._preview_mode == "fixed":
            shown = self._preview_enabled and self.rail.isVisible()
        if shown:
            self._preview_enabled = False
            self._rail_manual = False
            self._peek_shown = False
            self._apply_rail_visibility()
            self.preview_visibility_changed.emit(False)
            self.toast.show_message("页面预览：关", 1100)
        else:
            self._preview_enabled = True
            self._rail_manual = True
            self._peek_shown = True
            self._apply_rail_visibility()
            self.preview_visibility_changed.emit(True)
            self.toast.show_message("页面预览：开", 1100)
        self.update()

    def set_preview_visible(self, visible: bool, persist: bool = True) -> None:
        if visible == self._preview_enabled:
            return
        self._preview_enabled = visible
        self._apply_rail_visibility()
        if persist:
            self.preview_visibility_changed.emit(visible)
            self.toast.show_message(
                "页面预览：开" if visible else "页面预览：关", 1100
            )
        self.update()

    # ------------------------------------------------------------------
    # 预览栏：常驻 / 自动 / 隐藏
    # ------------------------------------------------------------------
    def _rail_rest_x(self) -> int:
        rw = self.rail.width()
        return 0 if self._rail_side == "left" else self.width() - rw

    def _rail_hidden_x(self) -> int:
        rw = self.rail.width()
        return -rw if self._rail_side == "left" else self.width()

    def _ensure_rail_geometry(self) -> None:
        rw = self.rail.width()
        self.rail.setGeometry(self._rail_rest_x(), 0, rw, self.height())
        self.rail.raise_()

    def _apply_rail_visibility(self) -> None:
        if self._peek_anim is not None:
            self._peek_anim.stop()
            self._peek_anim = None
        if self._rail_manual and self._preview_enabled:
            self._peek_timer.stop()
            self._peek_shown = True
            self._set_rail_peek(True)
            return
        if self._preview_mode == "fixed":
            self._peek_shown = False
            self.rail.setVisible(self._preview_enabled)
            if self._preview_enabled:
                self._ensure_rail_geometry()
                self.rail.set_current(self._page_shown)
                self.rail.refresh()
        elif self._preview_mode == "auto":
            if self._preview_enabled:
                self._set_rail_peek(self._peek_shown)
            else:
                self._peek_shown = False
                self.rail.hide()
        else:  # hidden
            self._peek_shown = False
            self.rail.hide()

    def _set_rail_peek(self, show: bool) -> None:
        if self._peek_anim is not None:
            self._peek_anim.stop()
            self._peek_anim = None
        rest = QPoint(self._rail_rest_x(), 0)
        hid = QPoint(self._rail_hidden_x(), 0)
        self._ensure_rail_geometry()
        if show:
            self.rail.move(hid)
            self.rail.show()
            self.rail.raise_()
            self.rail.set_current(self._page_shown)
            self.rail.refresh()
            anim = QPropertyAnimation(self.rail, b"pos", self)
            anim.setDuration(180)
            anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            anim.setStartValue(hid)
            anim.setEndValue(rest)
            anim.start()
            self._peek_anim = anim
        else:
            if not self.rail.isVisible():
                self._peek_shown = False
                return
            anim = QPropertyAnimation(self.rail, b"pos", self)
            anim.setDuration(180)
            anim.setEasingCurve(QEasingCurve.Type.InCubic)
            anim.setStartValue(self.rail.pos())
            anim.setEndValue(hid)
            anim.finished.connect(lambda: self.rail.setVisible(False))
            anim.start()
            self._peek_anim = anim

    def _show_peek(self) -> None:
        if self._preview_mode != "auto" or not self._preview_enabled:
            return
        self._peek_timer.stop()
        if not self._peek_shown:
            self._peek_shown = True
            self._set_rail_peek(True)

    def _hide_peek(self) -> None:
        if self._preview_mode != "auto":
            return
        if self._rail_manual or self._rail_hovered:
            return
        if self._peek_shown:
            self._peek_shown = False
            self._set_rail_peek(False)

    def _rail_hover_changed(self, hovering: bool) -> None:
        self._rail_hovered = hovering
        if self._preview_mode != "auto":
            return
        if hovering:
            self._show_peek()
        elif not self._rail_manual:
            self._peek_timer.start()

    def _near_peek_edge(self, x: float) -> bool:
        edge = 14.0
        if self._rail_side == "left":
            return x <= edge
        return x >= self.width() - edge

    def leaveEvent(self, event):
        if self._preview_mode == "auto":
            self._peek_timer.start()
        super().leaveEvent(event)

    # ------------------------------------------------------------------
    # 页面级操作：删除 / 复制 / 插入空白页
    # ------------------------------------------------------------------
    def _page_starts(self) -> list[int]:
        n = len(self.layout.pages) if self.layout else 1
        text = self.text
        first: dict[int, int] = {}
        if self.layout:
            for i, g in enumerate(self.layout.glyphs):
                if g is not None:
                    first.setdefault(g.page, i)
        starts = [len(text)] * n
        starts[0] = 0
        break_open: dict[int, int] = {}
        if self.layout:
            for k, p in self.layout.breaks:
                break_open.setdefault(p, k)
        for p in range(1, n):
            if p in first:
                starts[p] = first[p]
            elif p in break_open:
                starts[p] = break_open[p]
            else:
                starts[p] = starts[p - 1]
        return starts

    def _page_content_range(self, page: int) -> tuple[int, int]:
        if not self.layout:
            return 0, 0
        lo = None
        hi = None
        for i, g in enumerate(self.layout.glyphs):
            if g is not None and g.page == page:
                if lo is None:
                    lo = i
                hi = i + 1
        if lo is None:
            s = self._page_starts()[page]
            return s, s
        return lo, hi

    def delete_page(self, page: int) -> None:
        if not self.doc or self._reading_mode or not self.layout:
            return
        self.clear_selection()
        n = len(self.layout.pages)
        page = max(0, min(int(page), n - 1))
        self._record_undo()
        self._queue.clear()
        self._cur = None
        self._ghost = None
        self._rest = None
        starts = self._page_starts()
        lo = starts[page]
        hi = starts[page + 1] if page + 1 < n else len(self.text)
        self.text = (self.text[:lo] + self.text[hi:]).strip("\f\n\r")
        self.caret = max(0, min(lo, len(self.text)))
        self._rebuild()
        self._sync_page(animate=False)
        self._touch_document()
        self._update_im()
        self.show_toast(f"已删除第 {page + 1} 页")

    def request_delete_page(self, page: int) -> None:
        if not self.doc or not self.layout:
            return
        n = len(self.layout.pages)
        page = max(0, min(int(page), n - 1))
        lo, hi = self._page_content_range(page)
        preview = self.text[lo:hi].strip()
        if not preview:
            preview = "（本页为空）"
        elif len(preview) > 60:
            preview = preview[:60] + "…"
        if n <= 1:
            text = f"当前只有一页，删除后内容会清空。\n\n{preview}"
        else:
            text = f"将删除第 {page + 1} 页的文字：\n\n{preview}"
        from .shelf_dialogs import ConfirmDialog

        if ConfirmDialog.ask(self, "删除本页", text, "删除", danger=True):
            self.delete_page(page)

    def copy_page(self, page: int) -> None:
        if not self.doc or self._reading_mode or not self.layout:
            return
        self.clear_selection()
        n = len(self.layout.pages)
        page = max(0, min(int(page), n - 1))
        lo, hi = self._page_content_range(page)
        content = self.text[lo:hi]
        self._record_undo()
        self._queue.clear()
        self._cur = None
        self._ghost = None
        self._rest = None
        insert_at = hi
        self.text = self.text[:insert_at] + "\f" + content + self.text[insert_at:]
        self.caret = insert_at + 1 + len(content)
        self._rebuild()
        self._sync_page(animate=False)
        self._touch_document()
        self._update_im()
        self.show_toast(f"已复制第 {page + 1} 页")

    def insert_blank_page(self, page: int, before: bool = False) -> None:
        if not self.doc or self._reading_mode or not self.layout:
            return
        self.clear_selection()
        n = len(self.layout.pages)
        page = max(0, min(int(page), n - 1))
        lo, hi = self._page_content_range(page)
        self._record_undo()
        self._queue.clear()
        self._cur = None
        self._ghost = None
        self._rest = None
        pos = lo if before else hi
        self.text = self.text[:pos] + "\f" + self.text[pos:]
        self.caret = pos + 1
        self._rebuild()
        self._sync_page(animate=False)
        self._touch_document()
        self._update_im()
        label = "之前" if before else "之后"
        self.show_toast(f"已在第 {page + 1} 页{label}插入空白页")

    def _page_start_index(self, page: int) -> int:
        if not self.layout:
            return 0
        pl = self.layout.page(page)
        if pl.lines:
            return pl.lines[0].start
        idxs = [i for i, (p, x, y) in self.layout.carets.items() if p == page]
        return min(idxs) if idxs else len(self.text)

    def reload_settings(self) -> None:
        self._view_mode = str(self.settings.get("view_mode", "scroll"))
        self._page_fit = str(self.settings.get("page_fit", "window"))
        self._rail_side = str(self.settings.get("rail_side", "left"))
        self._night = bool(self.settings.get("night", False))
        self._typewriter = bool(self.settings.get("typewriter", False))
        self._focus_mode = bool(self.settings.get("focus_mode", False))
        self._focus_page = None
        self._pen_angle = int(self.settings.get("pen.angle", 38))
        self._pen_direction = str(self.settings.get("pen.direction", "right"))
        self._pen_kind = str(self.settings.get("pen.type", "fountain"))
        self._ink = str(self.settings.get("pen.ink", "black"))
        self._pen_trajectory = str(self.settings.get("pen_trajectory", "classic"))
        self._pen_rotate = bool(self.settings.get("pen_rotate", True))
        if self._pen_trajectory == "off":
            self._queue.clear()
            self._cur = None
            self._rest = None
            self._pen_heading = 0.0
            if self.layout:
                self._pen_pos = self._caret_point()
        self._preview_enabled = bool(self.settings.get("preview_visible", True))
        self._preview_mode = str(self.settings.get("preview_mode", "auto"))

        self.rail.set_thumb_size(str(self.settings.get("thumb_size", "medium")))
        rw = self.rail.width()
        self._peek_shown = False
        self._rail_manual = False
        self._rail_hovered = False
        self._apply_rail_visibility()

        self.glyph_cache.set_ink(self._current_ink())
        self._layer_rev += 1
        self._layer_cache.clear()
        self._clamp_scroll()
        if self.layout and not self._reading_mode:
            self._page_shown = self.layout.caret(self.caret)[0]
            self._scroll_to_page(self._page_shown, animate=False)
            self._ensure_caret_visible(animate=False)
        self.audio.apply(
            bool(self.settings.get("sound.enabled", False)),
            str(self.settings.get("sound.kind", "rain")),
            float(self.settings.get("sound.volume", 0.35)),
        )
        self.update()
        self._wake()

    def goto_page(self, page: int) -> None:
        if not self.layout:
            return
        self.clear_selection()
        self.picker.hide()
        self.font_picker.hide()
        page = max(0, min(int(page), len(self.layout.pages) - 1))
        self._queue.clear()
        self._cur = None
        self._ghost = None
        self._rest = None
        if self._reading_mode:
            self._page_shown = page
            self._scroll_to_page(page)
            self._update_chrome()
            self.rail.set_current(page)
            self.update()
            return
        start = self._page_start_index(page)
        if start != self.caret:
            self._set_caret(start, animate=False)
        else:
            self._page_shown = page
            self._sync_page(animate=False)
        self._scroll_to_page(page, animate=True)
        self._update_chrome()
        self.rail.set_current(page)
        self.update()

    def _update_reading_page(self) -> None:
        if not self.layout:
            return
        c = self._content_rect()
        y = c.center().y()
        for i, base in enumerate(self._page_rects()):
            if base is None:
                continue
            r = base.translated(0, -self._scroll)
            if r.top() <= y <= r.bottom():
                if i != self._page_shown:
                    self._page_shown = i
                    self._update_chrome()
                    self.rail.set_current(i)
                    self.update()
                return

    def toggle_reading(self) -> None:
        if not self.doc:
            return
        self._reading_mode = not self._reading_mode
        self._queue.clear()
        self._cur = None
        self._ghost = None
        self._rest = None
        if self._reading_mode:
            self.clear_selection()
            self.find_bar.hide()
            self._find_matches = []
            self._find_index = -1
            self._find_highlight = set()
            self._pen_alpha = 0.0
            self._pen_target = 0.0
            self._page_shown = self.layout.caret(self.caret)[0] if self.layout else 0
            self._scroll_to_page(self._page_shown, animate=True)
            self.show_toast("校对模式 · F2 返回")
        else:
            self._pen_target = 1.0
            self._sync_page(animate=False)
            self._ensure_caret_visible(animate=True)
            self._touch_activity()
            self.show_toast("已回到书写")
        self.update()
        self._wake()

    def _toggle_font_picker(self) -> None:
        if self.font_picker.isVisible():
            self.font_picker.hide()
            return
        self.picker.hide()
        if self.doc:
            self.font_picker.set_current(self.doc.font)
        x = (self.width() - self.font_picker.width()) // 2
        self.font_picker.move(max(8, x), ChromeBar.HEIGHT + 8)
        self.font_picker.show()
        self.font_picker.raise_()

    def apply_font(self, key: str) -> None:
        self.font_picker.hide()
        if not self.doc or key not in FONT_CHOICE_NAMES or key == self.doc.font:
            return
        self._view_page = None
        self._queue.clear()
        self._cur = None
        self._ghost = None
        self._rest = None
        self.doc.font = key
        self.glyph_cache.clear()
        self._rebuild(force_engine=True)
        self._sync_page()
        self._pen_pos = self._caret_point()
        self.font_picker.set_current(key)
        self._touch_document()
        self.rail.refresh()
        self.show_toast(f"字体：{FONT_CHOICE_NAMES[key]}")
        self._wake()
        self.update()

    # ------------------------------------------------------------------
    def _touch_document(self) -> None:
        if not self.doc:
            return
        self.doc.text = self.text
        self._save_timer.start()
        self._update_chrome()
        self.rail.refresh()
        if self.find_bar.isVisible():
            self._update_find_matches()
        self._touch_activity()
        self.update()

    # ------------------------------------------------------------------
    def insert_text(self, s: str) -> None:
        if not s or not self.doc or self._reading_mode:
            return
        s = s.replace("\r", "")
        s = "".join(
            ch for ch in s if ch in "\n\t\f" or ch >= " "
        )
        if not s:
            return
        self._view_page = None
        sel = self._selection()
        if sel is not None:
            a, b = sel
            self._record_undo()
            self.text = self.text[:a] + self.text[b:]
            self.caret = a
            self._sel_anchor = None
            self._sel_focus = None
            self._queue.clear()
            self._cur = None
        else:
            self._record_undo()
        pos = self.caret
        pending = [it.index for it in self._queue if it.kind == "char" and it.index >= 0]
        if self._cur is not None and self._cur.kind == "char":
            pending.append(self._cur.index)
        # 只有插到待写内容之前时才需要落定；正常连续打字时保留动画队列
        if pending and pos < max(pending):
            self._queue.clear()
            self._cur = None
        self.text = self.text[:pos] + s + self.text[pos:]
        self.caret = pos + len(s)
        self._ghost = None
        self._rebuild()
        self._sync_page()
        self._enqueue_inserted(pos, len(s))
        self._touch_document()
        self._update_im()

    def _record_undo(self) -> None:
        self.undo.push(self.text, self.caret)

    def _enqueue_inserted(self, pos: int, count: int) -> None:
        if not self.layout or count <= 0:
            return
        if count > 24:
            return
        if self._pen_trajectory == "off":
            self._queue.clear()
            self._cur = None
            self._rest = None
            self._pen_pos = self._caret_point()
            self.update()
            return
        for i in range(pos, min(pos + count, len(self.text))):
            g = self.layout.glyphs[i] if i < len(self.layout.glyphs) else None
            if g is not None and not g.ch.isspace():
                strokes: list[list[QPointF]] = []
                if self._pen_trajectory == "order":
                    strokes = STROKES.strokes(
                        g.ch, g.x, g.y, g.advance, self.font_px,
                        self.layout.ascent, self.layout.descent,
                    )
                pts = strokes[0] if strokes else reveal_points(
                    g.ch, g.x, g.y, g.advance, self.font_px,
                    self.layout.ascent, self.layout.descent,
                )
                self._queue.append(
                    _Pending(
                        kind="char", index=i, ch=g.ch, x=g.x, y=g.y,
                        advance=g.advance, points=pts, strokes=strokes,
                    )
                )
            else:
                _, x, y = self.layout.caret(min(i + 1, len(self.text)))
                self._queue.append(_Pending(kind="move", target=QPointF(x, y)))
        if self._queue:
            self._wake()

    def backspace(self) -> None:
        if self._delete_selection():
            return
        if not self.doc or self.caret <= 0 or self._reading_mode:
            return
        self._view_page = None
        self._record_undo()
        old = None
        if self.layout and self.caret - 1 < len(self.layout.glyphs):
            old = self.layout.glyphs[self.caret - 1]
        anim = self._pen_trajectory != "off"
        ghost = None
        if anim and old is not None:
            pts = reveal_points(
                old.ch, old.x, old.y, old.advance, self.font_px,
                self.layout.ascent, self.layout.descent,
            )
            ghost = _Ghost(old.ch, old.x, old.y, old.advance, old.page, pts, time.perf_counter())
        self._queue.clear()
        self._cur = None
        self.text = self.text[: self.caret - 1] + self.text[self.caret :]
        self.caret -= 1
        self._rebuild()
        self._sync_page(animate=False)
        self._ghost = ghost
        self._rest = None
        if anim:
            self._queue.append(_Pending(kind="move", target=self._caret_point()))
            self._wake()
        else:
            self._pen_pos = self._caret_point()
        self._touch_document()
        self._update_im()

    def delete_forward(self) -> None:
        if self._delete_selection():
            return
        if not self.doc or self.caret >= len(self.text) or self._reading_mode:
            return
        self._view_page = None
        self._record_undo()
        self._queue.clear()
        self._cur = None
        self.text = self.text[: self.caret] + self.text[self.caret + 1 :]
        self._rebuild()
        self._sync_page(animate=False)
        self._ghost = None
        self._touch_document()
        self._update_im()

    def undo_action(self) -> None:
        state = self.undo.undo(self.text, self.caret)
        if state is None:
            return
        self._apply_state(*state)

    def redo_action(self) -> None:
        state = self.undo.redo(self.text, self.caret)
        if state is None:
            return
        self._apply_state(*state)

    def _apply_state(self, text: str, caret: int) -> None:
        self._view_page = None
        self._queue.clear()
        self._cur = None
        self._ghost = None
        self._sel_anchor = None
        self._sel_focus = None
        self._selecting = False
        self.text = text
        self.caret = max(0, min(caret, len(text)))
        self._rebuild()
        self._sync_page(animate=False)
        self._pen_pos = self._caret_point()
        self._touch_document()
        self._update_im()

    # ------------------------------------------------------------------
    def _set_caret(self, index: int, animate: bool = True) -> None:
        if not self.layout or self._reading_mode:
            return
        index = max(0, min(index, len(self.text)))
        if not self._selecting:
            self.clear_selection()
        if index == self.caret:
            if self._view_page is not None:
                self._view_page = None
                self._sync_page(animate=True)
                self.update()
            return
        self._view_page = None
        self._queue.clear()
        self._cur = None
        self._rest = None
        self.caret = index
        self._sync_page(animate=True)
        target = self._caret_point()
        if animate:
            self._queue.append(_Pending(kind="move", target=target))
            self._wake()
        else:
            self._pen_pos = target
        self._touch_activity()
        self._update_im()
        self._update_chrome()
        self.update()

    def _caret_move(self, index: int, extend: bool) -> None:
        index = max(0, min(index, len(self.text)))
        if not extend:
            self._set_caret(index)
            return
        if self._sel_anchor is None:
            self._sel_anchor = self.caret
        self._sel_focus = index
        self._selecting = True
        self._set_caret(index, animate=False)
        self._selecting = False
        self.update()

    # ------------------------------------------------------------------
    # 鼠标框选
    # ------------------------------------------------------------------
    def _selection(self) -> tuple[int, int] | None:
        if self._sel_anchor is None or self._sel_focus is None:
            return None
        a, b = self._sel_anchor, self._sel_focus
        if a == b:
            return None
        return (min(a, b), max(a, b))

    def has_selection(self) -> bool:
        return self._selection() is not None

    def clear_selection(self) -> None:
        if self._sel_anchor is None and self._sel_focus is None:
            return
        self._sel_anchor = None
        self._sel_focus = None
        self.update()

    def _selection_index_at(self, pos: QPointF) -> int | None:
        """拖动时把鼠标位置换算成字符下标；拖出页面时贴到最近一页的首/末行。"""
        if not self.layout or not self.engine:
            return None
        hit = self._page_at_pos(pos)
        if hit is not None:
            page, px, py = hit
            return self.engine.index_at(self.layout, page, px, py)
        rects = self._page_rects()
        best = None
        best_d = float("inf")
        for i, base in enumerate(rects):
            if base is None:
                continue
            r = base.translated(0, -self._scroll)
            cy = min(max(pos.y(), r.top() + 1), r.bottom() - 1)
            d = abs(pos.y() - cy)
            if d < best_d:
                best_d = d
                best = (i, r, cy)
        if best is None:
            return None
        i, r, cy = best
        px = min(max(pos.x(), MARGIN_LEFT), PAGE_W - MARGIN_RIGHT)
        py = min(max(cy - r.top(), 0.0), PAGE_H)
        return self.engine.index_at(self.layout, i, px, py)

    def _paint_highlight_runs(self, p: QPainter, page: int, hit, color: QColor) -> None:
        if self.layout is None:
            return
        vertical = self.layout.vertical
        p.save()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        for line in self.layout.page(page).lines:
            first = None
            last = None
            for g in line.glyphs:
                if hit(g.index):
                    if first is None:
                        first = g
                    last = g
                else:
                    if first is not None and last is not None:
                        self._draw_highlight_run(p, first, last, vertical)
                    first = None
                    last = None
            if first is not None and last is not None:
                self._draw_highlight_run(p, first, last, vertical)
        p.restore()

    def _draw_highlight_run(self, p: QPainter, first, last, vertical: bool) -> None:
        assert self.layout is not None
        if vertical:
            x0 = min(first.x, last.x) - 2.0
            x1 = max(first.x + first.advance, last.x + last.advance) + 2.0
            y0 = first.y - self.layout.ascent - 2.0
            y1 = last.y + self.layout.descent + 2.0
        else:
            x0 = first.x
            x1 = last.x + last.advance
            y0 = first.y - self.layout.ascent - 2.0
            y1 = first.y + self.layout.descent + 2.0
        p.drawRoundedRect(QRectF(x0, y0, x1 - x0, y1 - y0), 2.0, 2.0)

    def _paint_find_highlights(self, p: QPainter, page: int) -> None:
        if (
            not self._find_highlight
            or not self.find_bar.isVisible()
            or self.layout is None
            or self._reading_mode
        ):
            return
        col = QColor(226, 192, 96, 82) if not self._night else QColor(232, 204, 128, 58)
        self._paint_highlight_runs(
            p, page, lambda idx: idx in self._find_highlight, col
        )

    def _paint_selection(self, p: QPainter, page: int) -> None:
        sel = self._selection()
        if sel is None or self.layout is None or self._reading_mode:
            return
        a, b = sel
        col = QColor(198, 156, 90, 96) if not self._night else QColor(240, 214, 160, 70)
        self._paint_highlight_runs(p, page, lambda idx: a <= idx < b, col)

    def _delete_selection(self) -> bool:
        sel = self._selection()
        if sel is None or not self.doc or self._reading_mode:
            return False
        a, b = sel
        self._record_undo()
        self._queue.clear()
        self._cur = None
        self._ghost = None
        self._rest = None
        self._view_page = None
        self.text = self.text[:a] + self.text[b:]
        self.caret = a
        self._sel_anchor = None
        self._sel_focus = None
        self._rebuild()
        self._sync_page(animate=False)
        self._touch_document()
        self._update_im()
        return True

    # ------------------------------------------------------------------
    # 剪贴板：纯文本
    # ------------------------------------------------------------------
    def _selected_text(self) -> str:
        sel = self._selection()
        if sel is None:
            return ""
        return self.text[sel[0]:sel[1]]

    def copy_selection(self) -> bool:
        text = self._selected_text()
        if not text:
            self.show_toast("先选中文字")
            return False
        QApplication.clipboard().setText(text)
        self.show_toast(f"已复制 {len(text)} 字")
        return True

    def cut_selection(self) -> bool:
        text = self._selected_text()
        if not text:
            self.show_toast("先选中文字")
            return False
        QApplication.clipboard().setText(text)
        n = len(text)
        self._delete_selection()
        self.show_toast(f"已剪切 {n} 字")
        return True

    def paste_clipboard(self) -> None:
        if not self.doc or self._reading_mode:
            return
        data = QApplication.clipboard().text()
        if not data:
            self.show_toast("剪贴板为空")
            return
        data = data.replace("\r\n", "\n").replace("\r", "\n")
        data = data.replace("\t", "    ")
        self.insert_text(data)
        self.show_toast("已粘贴")

    def select_all(self) -> None:
        if not self.doc:
            return
        if not self.text:
            self._sel_anchor = None
            self._sel_focus = None
        else:
            self._sel_anchor = 0
            self._sel_focus = len(self.text)
        self._selecting = False
        self.update()

    # ------------------------------------------------------------------
    # 查找替换
    # ------------------------------------------------------------------
    def _compute_find_matches(self) -> list[tuple[int, int]]:
        query = self.find_bar.query()
        if not query:
            return []
        text = self.text
        if self.find_bar.case_sensitive():
            hay, needle = text, query
        else:
            hay, needle = text.lower(), query.lower()
        out: list[tuple[int, int]] = []
        start = 0
        n = len(needle)
        while n > 0:
            i = hay.find(needle, start)
            if i < 0:
                break
            out.append((i, i + n))
            start = i + max(1, n)
        return out

    def _update_find_matches(self) -> list[tuple[int, int]]:
        self._find_matches = self._compute_find_matches()
        self._find_highlight = set()
        for a, b in self._find_matches:
            self._find_highlight.update(range(a, b))
        if self._find_index >= len(self._find_matches):
            self._find_index = -1
        self.find_bar.set_count(self._find_index, len(self._find_matches))
        return self._find_matches

    def _on_find_query(self) -> None:
        if not self.find_bar.isVisible():
            return
        matches = self._update_find_matches()
        if not matches:
            self._find_index = -1
            self.find_bar.set_count(-1, 0)
            self.update()
            return
        idx = next((i for i, (a, _b) in enumerate(matches) if a >= self.caret), 0)
        self._select_match(idx)

    def show_find(self, replace: bool = False) -> None:
        if self._reading_mode:
            return
        if not self.find_bar.isVisible():
            sel = self._selection()
            if sel is not None:
                snippet = self.text[sel[0]:sel[1]].strip()
                if (
                    snippet
                    and "\n" not in snippet
                    and "\f" not in snippet
                    and len(snippet) <= 80
                ):
                    self.find_bar.set_query(snippet)
            self._position_find_bar()
            self.find_bar.show_find(replace)
            self._clamp_scroll()
            self._on_find_query()
        else:
            self.find_bar.focus_field(replace)

    def _position_find_bar(self) -> None:
        w = self.find_bar.width()
        x = (self.width() - w) // 2
        y = ChromeBar.HEIGHT + 8
        self.find_bar.move(max(8, x), y)

    def _select_match(self, idx: int) -> None:
        if not (0 <= idx < len(self._find_matches)):
            return
        a, b = self._find_matches[idx]
        self._find_index = idx
        self._sel_anchor = a
        self._sel_focus = b
        self._selecting = False
        self.caret = a
        self._view_page = None
        self._queue.clear()
        self._cur = None
        self._rest = None
        self._sync_page(animate=True)
        self._pen_pos = self._caret_point()
        self.find_bar.set_count(idx, len(self._find_matches))
        self.update()

    def _find_next(self, direction: int = 1) -> None:
        if not self.find_bar.isVisible():
            return
        matches = self._find_matches or self._update_find_matches()
        if not matches:
            self.find_bar.set_count(-1, 0)
            return
        if self._find_index < 0:
            if direction > 0:
                cand = [i for i, (a, _b) in enumerate(matches) if a >= self.caret]
                idx = cand[0] if cand else 0
            else:
                cand = [i for i, (_a, b) in enumerate(matches) if b <= self.caret]
                idx = cand[-1] if cand else len(matches) - 1
        else:
            idx = (self._find_index + (1 if direction > 0 else -1)) % len(matches)
        self._select_match(idx)

    def _replace_current(self) -> None:
        if not self.find_bar.isVisible() or not self._find_matches:
            return
        if self._find_index < 0:
            return
        a, b = self._find_matches[self._find_index]
        repl = self.find_bar.replacement()
        self._record_undo()
        self.text = self.text[:a] + repl + self.text[b:]
        self.caret = a + len(repl)
        self._sel_anchor = None
        self._sel_focus = None
        self._view_page = None
        self._queue.clear()
        self._cur = None
        self._rest = None
        self._rebuild()
        self._touch_document()
        self._update_find_matches()
        if self._find_matches:
            idx = next(
                (i for i, (x, _y) in enumerate(self._find_matches) if x >= self.caret),
                0,
            )
            self._select_match(idx)
        else:
            self.find_bar.set_count(-1, 0)
            self._sync_page(animate=False)
        self._update_im()
        self.show_toast("已替换")

    def _replace_all(self) -> None:
        if not self.find_bar.isVisible():
            return
        matches = list(self._find_matches)
        if not matches:
            return
        repl = self.find_bar.replacement()
        self._record_undo()
        text = self.text
        for a, b in reversed(matches):
            text = text[:a] + repl + text[b:]
        self.text = text
        self.caret = min(matches[0][0], len(text))
        self._sel_anchor = None
        self._sel_focus = None
        self._view_page = None
        self._queue.clear()
        self._cur = None
        self._rest = None
        self._rebuild()
        self._touch_document()
        self._update_find_matches()
        self.find_bar.set_count(-1, len(self._find_matches))
        self._sync_page(animate=False)
        self._update_im()
        self.show_toast(f"已替换 {len(matches)} 处")

    def _close_find(self) -> None:
        self.find_bar.hide()
        self._find_matches = []
        self._find_index = -1
        self._find_highlight = set()
        self._clamp_scroll()
        if self.layout and not self._reading_mode:
            self._ensure_caret_visible(animate=False)
        self.update()
        self.setFocus()

    def _update_im(self) -> None:
        QGuiApplication.inputMethod().update(Qt.InputMethodQuery.ImQueryAll)

    def _toggle_maximize(self) -> None:
        w = self.window()
        if w.isMaximized() or w.isFullScreen():
            w.showNormal()
        else:
            w.showMaximized()

    # ------------------------------------------------------------------
    def _rename(self, title: str) -> None:
        if not self.doc:
            return
        self.doc.title = title
        self.save_now(rename=True)
        self.show_toast(f"已改名为「{title}」")
        self._update_chrome()

    def cycle_font_size(self) -> None:
        if not self.doc:
            return
        self.picker.hide()
        self.font_picker.hide()
        order = ["small", "medium", "large"]
        i = order.index(self.doc.font_size) if self.doc.font_size in order else 1
        self._view_page = None
        self.doc.font_size = order[(i + 1) % 3]
        self._queue.clear()
        self._cur = None
        self._rebuild()
        self._sync_page()
        self._pen_pos = self._caret_point()
        self._touch_document()
        self.rail.refresh()
        self.show_toast(f"字号：{FONT_SIZE_NAMES[self.doc.font_size]}")
        self._wake()

    def _toggle_paper_picker(self) -> None:
        if self.picker.isVisible():
            self.picker.hide()
            return
        self.font_picker.hide()
        if self.doc:
            self.picker.set_current(self.doc.paper)
        x = (self.width() - self.picker.width()) // 2
        self.picker.move(max(8, x), ChromeBar.HEIGHT + 8)
        self.picker.show()
        self.picker.raise_()

    def apply_paper(self, key: str) -> None:
        if not self.doc or key not in PAPERS or key == self.doc.paper:
            self.picker.hide()
            return
        self.doc.paper = key
        self._paper_anim = time.perf_counter()
        self.picker.hide()
        self._save_timer.start()
        self.show_toast(f"纸张：{PAPER_NAMES.get(key, key)}")
        self.rail.update()
        self._wake()
        self.update()

    # ------------------------------------------------------------------
    def show_toast(self, text: str, ms: int = 1700) -> None:
        self.toast.show_message(text, ms)

    def export_pdf(self) -> None:
        if not self.doc:
            return
        self.picker.hide()
        self.font_picker.hide()
        from ..core.export import export_document
        from ..config import docs_dir

        default = docs_dir() / f"{safe_filename(self.doc.title)}.pdf"
        path, _ = QFileDialog.getSaveFileName(
            self, "导出 PDF", str(default), "PDF 文件 (*.pdf)"
        )
        if not path:
            return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            export_document(self.doc, Path(path), self.settings)
            self.show_toast("已导出 PDF")
        except Exception as e:  # pragma: no cover - 文件系统异常
            self.show_toast(f"导出失败：{e}")
        finally:
            QApplication.restoreOverrideCursor()

    def save_now(self, rename: bool = False) -> None:
        self._save_timer.stop()
        if not self.doc:
            return
        try:
            self.doc.text = self.text
            save_document(
                self.doc,
                backup=bool(self.settings.get("auto_backup", True)),
            )
            self.document_saved.emit(self.doc)
        except Exception as e:  # pragma: no cover
            self.show_toast(f"保存失败：{e}")

    def detach_document(self) -> None:
        """回到书架后卸下文稿，避免旧对象在书架改名 / 移动后写回旧路径。"""
        self._save_timer.stop()
        self._idle_timer.stop()
        self._timer.stop()
        self._sel_anchor = None
        self._sel_focus = None
        self._selecting = False
        self.find_bar.hide()
        self._find_matches = []
        self._find_index = -1
        self._find_highlight = set()
        self.doc = None

    def apply_ui_scale(self) -> None:
        self.chrome.apply_ui_scale()
        self.picker.apply_ui_scale()
        self.font_picker.apply_ui_scale()
        self.toast.apply_ui_scale()
        self.find_bar.apply_ui_scale()
        if self.find_bar.isVisible():
            self._position_find_bar()
            self._clamp_scroll()
        self.update()

    # ------------------------------------------------------------------
    def _stroke_duration(self, points: list[QPointF], speed: float) -> float:
        length = sum(
            math.hypot(b.x() - a.x(), b.y() - a.y())
            for a, b in zip(points, points[1:])
        )
        return max(0.02, min(0.07, 0.018 + length / 1200.0)) / max(0.01, speed)

    def _start_next(self, now: float) -> None:
        while self._queue:
            item = self._queue.popleft()
            speed = 1.0 + min(7.0, len(self._queue) * 0.55)
            item.move_from = QPointF(self._pen_pos)
            if item.kind == "move":
                item.move_to = item.target
            else:
                if item.index >= len(self.text) or not self.layout:
                    continue
                g = self.layout.glyphs[item.index] if item.index < len(self.layout.glyphs) else None
                if g is None:
                    _, x, y = self.layout.caret(min(item.index + 1, len(self.text)))
                    item.kind = "move"
                    item.move_to = QPointF(x, y)
                else:
                    strokes: list[list[QPointF]] = []
                    if self._pen_trajectory == "order":
                        strokes = STROKES.strokes(
                            g.ch, g.x, g.y, g.advance, self.font_px,
                            self.layout.ascent, self.layout.descent,
                        )
                    if strokes:
                        item.strokes = strokes
                        item.stroke_i = 0
                        item.points = strokes[0]
                        item.write_dur = self._stroke_duration(strokes[0], speed)
                    else:
                        item.strokes = []
                        item.points = reveal_points(
                            g.ch, g.x, g.y, g.advance, self.font_px,
                            self.layout.ascent, self.layout.descent,
                        )
                        wide = item.advance >= self.font_px * 0.75
                        item.write_dur = (0.145 if wide else 0.075) / speed
                    item.move_to = item.points[0]
            d = math.hypot(
                item.move_to.x() - item.move_from.x(),
                item.move_to.y() - item.move_from.y(),
            )
            item.ctrl = QPointF(
                (item.move_from.x() + item.move_to.x()) / 2.0
                - (item.move_to.y() - item.move_from.y()) * 0.05,
                (item.move_from.y() + item.move_to.y()) / 2.0
                + (item.move_to.x() - item.move_from.x()) * 0.05
                - min(30.0, 8.0 + d * 0.16),
            )
            item.move_dur = max(0.042, min(0.17, 0.042 + d / 900.0)) / speed
            item.phase = "move"
            item.t0 = now
            self._cur = item
            return

    def _finish_item(self) -> None:
        self._cur = None
        if self._queue:
            self._wake()
        else:
            self._start_rest()

    def _start_rest(self) -> None:
        target = self._caret_point()
        d = math.hypot(
            target.x() - self._pen_pos.x(), target.y() - self._pen_pos.y()
        )
        if d < 0.8:
            self._pen_pos = target
            self._rest = None
        else:
            self._rest = _Rest(
                QPointF(self._pen_pos), target, time.perf_counter(),
                max(0.04, min(0.12, 0.03 + d / 900.0)),
            )
        self._wake()

    # ------------------------------------------------------------------
    def _tick(self) -> None:
        now = time.perf_counter()
        active = False

        if len(self._queue) > 12:
            while len(self._queue) > 3:
                self._queue.popleft()
            active = True

        if self._cur is None and self._queue:
            self._start_next(now)
        if self._cur is not None:
            active = True
            item = self._cur
            elapsed = now - item.t0
            if item.phase == "move":
                f = min(1.0, elapsed / max(0.001, item.move_dur))
                self._pen_pos = bezier(
                    item.move_from, item.ctrl, item.move_to, ease_out_cubic(f)
                )
                if self._pen_trajectory == "order" and self._pen_rotate:
                    diff = ((0.0 - self._pen_heading + 180.0) % 360.0) - 180.0
                    self._pen_heading += diff * 0.22
                if f >= 1.0:
                    item.phase = "write"
                    item.t0 = now
                    item.reveal = 0.0
                    if item.kind == "char" and item.points:
                        self._pen_pos = item.points[0]
                    else:
                        self._finish_item()
                active = True
            else:
                f = min(1.0, elapsed / max(0.001, item.write_dur))
                item.reveal = f
                if item.points:
                    self._pen_pos = point_at(item.points, f)
                    if self._pen_trajectory == "order" and self._pen_rotate:
                        target = max(
                            -24.0, min(24.0, tangent_deg(item.points, f) * 0.18)
                        )
                        diff = ((target - self._pen_heading + 180.0) % 360.0) - 180.0
                        self._pen_heading += diff * 0.25
                if f >= 1.0:
                    if item.strokes and item.stroke_i + 1 < len(item.strokes):
                        item.stroke_i += 1
                        item.points = item.strokes[item.stroke_i]
                        item.reveal = 0.0
                        item.phase = "move"
                        item.move_from = QPointF(self._pen_pos)
                        item.move_to = item.points[0]
                        speed = 1.0 + min(7.0, len(self._queue) * 0.55)
                        item.move_dur = 0.03 / speed
                        item.write_dur = self._stroke_duration(item.points, speed)
                        d = math.hypot(
                            item.move_to.x() - item.move_from.x(),
                            item.move_to.y() - item.move_from.y(),
                        )
                        item.ctrl = QPointF(
                            (item.move_from.x() + item.move_to.x()) / 2.0,
                            (item.move_from.y() + item.move_to.y()) / 2.0
                            - min(10.0, 3.0 + d * 0.08),
                        )
                        item.t0 = now
                    else:
                        self._finish_item()
                active = True

        if self._cur is None and abs(self._pen_heading) > 0.1:
            self._pen_heading *= 0.86
            if abs(self._pen_heading) <= 0.1:
                self._pen_heading = 0.0
            active = True

        if self._rest is not None:
            f = min(1.0, (now - self._rest.t0) / max(0.001, self._rest.dur))
            e = ease_out_cubic(f)
            self._pen_pos = QPointF(
                self._rest.a.x() + (self._rest.b.x() - self._rest.a.x()) * e,
                self._rest.a.y() + (self._rest.b.y() - self._rest.a.y()) * e,
            )
            if f >= 1.0:
                self._rest = None
            else:
                active = True

        if self._ghost is not None:
            if now - self._ghost.t0 >= self._ghost.dur:
                self._ghost = None
            else:
                active = True

        if abs(self._scroll_target - self._scroll) > 0.4:
            self._scroll += (self._scroll_target - self._scroll) * 0.28
            if abs(self._scroll_target - self._scroll) <= 0.4:
                self._scroll = self._scroll_target
            active = True
            if self._reading_mode:
                self._update_reading_page()

        if abs(self._pen_alpha - self._pen_target) > 0.004:
            step = max(0.0, now - self._last_tick) / 0.42
            if self._pen_alpha < self._pen_target:
                self._pen_alpha = min(self._pen_target, self._pen_alpha + step)
            else:
                self._pen_alpha = max(self._pen_target, self._pen_alpha - step)
            active = True

        self._last_tick = now
        if active:
            self.update()
        else:
            self._timer.stop()

    # ------------------------------------------------------------------
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        if self._night:
            desk = QLinearGradient(0, 0, 0, self.height())
            desk.setColorAt(0.0, QColor("#35322B"))
            desk.setColorAt(1.0, QColor("#211F1B"))
        else:
            desk = QLinearGradient(0, 0, 0, self.height())
            desk.setColorAt(0.0, QColor("#DED9CE"))
            desk.setColorAt(1.0, QColor("#C8C2B5"))
        p.fillRect(self.rect(), desk)
        glow = QRadialGradient(
            QPointF(self.width() / 2, self.height() * 0.46),
            max(self.width(), self.height()) * 0.62,
        )
        if self._night:
            glow.setColorAt(0.0, QColor(255, 230, 190, 14))
            glow.setColorAt(1.0, QColor(255, 230, 190, 0))
        else:
            glow.setColorAt(0.0, QColor(255, 250, 240, 34))
            glow.setColorAt(1.0, QColor(255, 250, 240, 0))
        p.fillRect(self.rect(), glow)

        if not self.layout or not self.doc:
            p.end()
            return

        now = time.perf_counter()
        scale = self._page_scale()
        S = self.devicePixelRatioF() * scale
        content = self._content_rect()

        for i, base in enumerate(self._page_rects()):
            if base is None:
                continue
            rect = base.translated(0, -self._scroll)
            if rect.bottom() < content.top() - 40 or rect.top() > content.bottom() + 40:
                continue
            shadow_alpha = 46 if self._night else 26
            for spread, alpha in ((12, shadow_alpha // 3), (5, shadow_alpha // 2), (1, shadow_alpha)):
                sr = rect.adjusted(-spread, -spread + 7, spread, spread + 7)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(0, 0, 0, alpha))
                p.drawRoundedRect(sr, 2.5, 2.5)

            p.save()
            p.translate(rect.topLeft())
            p.scale(scale, scale)
            paper = render_paper(
                self.doc.paper,
                self.font_px,
                self.layout.pitch,
                self.layout.baseline0,
                self.layout.lines_per_page,
                S,
                night=self._night,
                vertical=self.layout.vertical,
                column_pitch=self.layout.column_pitch,
                char_step=self.layout.char_step,
                columns_per_page=self.layout.columns_per_page,
            )
            p.drawPixmap(QPointF(0, 0), paper)
            p.setClipRect(QRectF(0, 0, PAGE_W, PAGE_H))
            self._paint_find_highlights(p, i)
            self._paint_selection(p, i)
            self._paint_page_text(p, i, S, now)
            self._paint_page_number(p, i)
            if i == self._page_shown:
                self._paint_ghost(p, i, S, now)
                self._paint_preedit(p)
            p.restore()

        if (
            self._pen_alpha > 0.02
            and not self._reading_mode
            and self.page_is_visible(self._page_shown)
        ):
            rect = self._page_rect(self._page_shown)
            if rect is not None:
                moving = self._cur is not None and self._cur.phase == "move"
                p.save()
                p.translate(rect.topLeft())
                p.scale(scale, scale)
                draw_pen(
                    p,
                    self._pen_pos,
                    self.font_px,
                    self._pen_alpha * (0.93 if moving else 1.0),
                    angle=self._pen_angle,
                    direction=self._pen_direction,
                    kind=self._pen_kind,
                    night=self._night,
                    heading=self._pen_heading if self._pen_trajectory == "order" else 0.0,
                )
                p.restore()
        p.end()

    def page_is_visible(self, page: int) -> bool:
        rect = self._page_rect(page)
        if rect is None:
            return False
        c = self._content_rect()
        return rect.bottom() >= c.top() and rect.top() <= c.bottom()

    def _page_layer(self, page: int, S: float) -> QPixmap:
        key = (page, self._layer_rev, round(S, 3), self._current_ink(), self._night)
        hit = self._layer_cache.get(key)
        if hit is not None:
            self._layer_cache.move_to_end(key)
            return hit
        pm = QPixmap(
            max(2, int(math.ceil(PAGE_W * S))),
            max(2, int(math.ceil(PAGE_H * S))),
        )
        pm.setDevicePixelRatio(S)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        assert self.layout is not None
        for line in self.layout.page(page).lines:
            for g in line.glyphs:
                gpm, dx, dy = self.glyph_cache.get(
                    g.ch, self.font, self._glyph_key, self.font_px, S
                )
                p.drawPixmap(QPointF(g.x + dx, g.y + dy), gpm)
        p.end()
        self._layer_cache[key] = pm
        while len(self._layer_cache) > 6:
            self._layer_cache.popitem(last=False)
        return pm

    def _animating_layer(self, page: int, S: float) -> QPixmap:
        """在页坐标系里渲染正在书写的页，保证与缓存层逐像素一致。

        之前直接在缩放后的画布上逐字 drawPixmap，和缓存层的亚像素取整路径不同，
        点击 / 输入时会在两种渲染之间来回切换，视觉上就是文字抖动。改为先画进
        与缓存层同样 DPR 的页位图，再整页贴上去。
        """
        assert self.layout is not None
        w = max(2, int(math.ceil(PAGE_W * S)))
        h = max(2, int(math.ceil(PAGE_H * S)))
        pm = self._anim_pm
        if (
            pm is None
            or pm.width() != w
            or pm.height() != h
            or abs(pm.devicePixelRatio() - S) > 1e-3
        ):
            pm = QPixmap(w, h)
            pm.setDevicePixelRatio(S)
            self._anim_pm = pm
        pm.fill(Qt.GlobalColor.transparent)
        q = QPainter(pm)
        q.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        q.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        reveals: dict[int, float] = {}
        for item in self._queue:
            if item.kind == "char" and item.index >= 0:
                reveals[item.index] = 0.0
        if self._cur is not None and self._cur.kind == "char":
            reveals[self._cur.index] = self._cur.reveal

        radius = brush_radius(self.font_px)
        for line in self.layout.page(page).lines:
            for g in line.glyphs:
                r = reveals.get(g.index)
                if r is not None and r <= 0.002:
                    continue
                gpm, dx, dy = self.glyph_cache.get(
                    g.ch, self.font, self._glyph_key, self.font_px, S
                )
                if r is None:
                    q.drawPixmap(QPointF(g.x + dx, g.y + dy), gpm)
                elif self._cur is not None and self._cur.strokes:
                    q.save()
                    q.setClipPath(
                        reveal_clip_strokes(
                            self._cur.strokes, self._cur.stroke_i, r, radius
                        )
                    )
                    q.drawPixmap(QPointF(g.x + dx, g.y + dy), gpm)
                    q.restore()
                elif r >= 0.94:
                    q.drawPixmap(QPointF(g.x + dx, g.y + dy), gpm)
                else:
                    if self._cur is None:
                        continue
                    q.save()
                    q.setClipPath(reveal_clip(self._cur.points, r, radius))
                    q.drawPixmap(QPointF(g.x + dx, g.y + dy), gpm)
                    q.restore()
        q.end()
        return pm

    def _paint_page_text(self, p: QPainter, page: int, S: float, now: float) -> None:
        assert self.layout is not None
        current = page == self._page_shown
        animating = current and (
            self._cur is not None or bool(self._queue) or self._ghost is not None
        )
        if not animating:
            p.drawPixmap(QPointF(0, 0), self._page_layer(page, S))
            return
        p.drawPixmap(QPointF(0, 0), self._animating_layer(page, S))

    def _paint_ghost(self, p: QPainter, page: int, S: float, now: float) -> None:
        g = self._ghost
        if g is None or not self.layout or g.page != page:
            return
        f = (now - g.t0) / max(0.001, g.dur)
        if f >= 1.0:
            return
        r = 1.0 - f
        gpm, dx, dy = self.glyph_cache.get(
            g.ch, self.font, self._glyph_key, self.font_px, S
        )
        p.save()
        p.setOpacity(max(0.0, 0.55 + 0.45 * r))
        if r < 0.94:
            p.setClipPath(reveal_clip(g.points, r, brush_radius(self.font_px)))
        p.drawPixmap(QPointF(g.x + dx, g.y + dy), gpm)
        p.restore()

    def _paint_page_number(self, p: QPainter, page: int) -> None:
        if not self.layout or not self.settings.get("page_numbers.show", True):
            return
        total = len(self.layout.pages)
        fmt = str(self.settings.get("page_numbers.format", "number"))
        text = page_number_text(page, total, fmt)
        f = BOOK.make_font("wenkai", max(8.0, self.font_px * 0.40))
        p.save()
        p.setFont(f)
        col = QColor("#EDE6D6" if self._night else "#6F6A60")
        col.setAlpha(210)
        p.setPen(col)
        y = PAGE_H - MARGIN_BOTTOM * 0.44
        if str(self.settings.get("page_numbers.position", "bottom_center")) == "bottom_right":
            p.drawText(
                QRectF(PAGE_W - MARGIN_RIGHT - 160, y - 16, 160, 24),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                text,
            )
        else:
            p.drawText(
                QRectF(0, y - 16, PAGE_W, 24),
                Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter,
                text,
            )
        p.restore()

    def _paint_preedit(self, p: QPainter) -> None:
        if not self._preedit or not self.layout:
            return
        _, x, y = self.layout.caret(self.caret)
        p.save()
        p.setFont(self.font)
        col = QColor(self._current_ink())
        col.setAlpha(140)
        p.setPen(col)
        p.drawText(QPointF(x, y), self._preedit)
        p.restore()

    # ------------------------------------------------------------------
    # ------------------------------------------------------------------
    def resizeEvent(self, event):
        rw = self.rail.width()
        if self._rail_side == "right":
            self.rail.setGeometry(self.width() - rw, 0, rw, self.height())
        else:
            self.rail.setGeometry(0, 0, rw, self.height())
        self.chrome.setGeometry(0, 0, self.width(), ChromeBar.HEIGHT)
        if self.picker.isVisible():
            x = (self.width() - self.picker.width()) // 2
            self.picker.move(max(8, x), ChromeBar.HEIGHT + 8)
        if self.font_picker.isVisible():
            x = (self.width() - self.font_picker.width()) // 2
            self.font_picker.move(max(8, x), ChromeBar.HEIGHT + 8)
        if self.find_bar.isVisible():
            self._position_find_bar()
        self.toast.hide()
        self._clamp_scroll()
        if self.layout and not self._reading_mode:
            self._ensure_caret_visible(animate=False)
        super().resizeEvent(event)

    def _page_at_pos(self, pos: QPointF):
        if not self.layout:
            return None
        s = self._page_scale()
        for i, base in enumerate(self._page_rects()):
            if base is None:
                continue
            r = base.translated(0, -self._scroll)
            if r.contains(pos):
                return i, (pos.x() - r.left()) / s, (pos.y() - r.top()) / s
        return None

    def mouseMoveEvent(self, event):
        y = event.position().y()
        if y < 14:
            self.chrome.show_bar()
        else:
            self.chrome.hide_later(900)
        self._pen_target = 1.0
        self._touch_activity()
        hit = self._page_at_pos(event.position())
        if hit is not None and not self._reading_mode:
            self.setCursor(self._dot_cursor)
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)
        if (
            self._selecting
            and (event.buttons() & Qt.MouseButton.LeftButton)
            and not self._reading_mode
        ):
            idx = self._selection_index_at(event.position())
            if idx is not None and idx != self._sel_focus:
                self._sel_focus = idx
                self._set_caret(idx, animate=False)
        if self._preview_mode == "auto" and self._preview_enabled:
            if self._near_peek_edge(event.position().x()):
                self._show_peek()
            elif not self._rail_hovered and self._peek_shown:
                self._peek_timer.start()
        super().mouseMoveEvent(event)

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        if self.picker.isVisible():
            self.picker.hide()
        if self.font_picker.isVisible():
            self.font_picker.hide()
        pos = event.position()
        if pos.y() < 14:
            self.chrome.show_bar()
            return
        hit = self._page_at_pos(pos)
        if hit is None or not self.layout or not self.engine:
            self.clear_selection()
            self._selecting = False
            self.update()
            return
        page, px, py = hit
        if self._reading_mode:
            self._page_shown = page
            self._scroll_to_page(page)
            self._update_chrome()
            self.rail.set_current(page)
            self.update()
            return
        idx = self.engine.index_at(self.layout, page, px, py)
        shift = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        if shift:
            if self._sel_anchor is None:
                self._sel_anchor = self.caret
            self._sel_focus = idx
            self._selecting = True
            self._set_caret(idx, animate=False)
        else:
            self._sel_anchor = idx
            self._sel_focus = idx
            self._selecting = True
            self._set_caret(idx, animate=True)
        self.setFocus()
        self.update()

    def mouseDoubleClickEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton or self._reading_mode:
            return
        hit = self._page_at_pos(event.position())
        if hit is None or not self.layout or not self.engine:
            return
        page, px, py = hit
        idx = self.engine.index_at(self.layout, page, px, py)
        a, b = self._sentence_bounds(idx)
        self._sel_anchor = a
        self._sel_focus = b
        self._selecting = False
        self.caret = b
        self._view_page = None
        self._queue.clear()
        self._cur = None
        self._rest = None
        self._sync_page(animate=False)
        self._pen_pos = self._caret_point()
        self._update_chrome()
        self.update()

    def _sentence_bounds(self, index: int) -> tuple[int, int]:
        text = self.text
        n = len(text)
        index = max(0, min(index, n))
        stops = "。！？!?；;\n\f"
        a = index
        while a > 0 and text[a - 1] not in stops:
            a -= 1
        b = index
        while b < n and text[b] not in stops:
            b += 1
        if b < n and text[b] in "。！？!?；;":
            b += 1
        if a == b and b < n:
            b += 1
        return a, b

    def contextMenuEvent(self, event):
        if self._reading_mode or not self.layout or not self.engine:
            return
        hit = self._page_at_pos(QPointF(event.pos()))
        if hit is None:
            return
        page, px, py = hit
        idx = self.engine.index_at(self.layout, page, px, py)
        sel = self._selection()
        if sel is None or not (sel[0] <= idx <= sel[1]):
            self._sel_anchor = None
            self._sel_focus = None
            self._selecting = False
            self._set_caret(idx, animate=False)
        menu = QMenu(self)
        menu.setStyleSheet(MENU_QSS)
        has_sel = self._selection() is not None
        action = menu.addAction("复制", lambda: self.copy_selection())
        action.setEnabled(has_sel)
        action = menu.addAction("剪切", lambda: self.cut_selection())
        action.setEnabled(has_sel)
        action = menu.addAction("粘贴", lambda: self.paste_clipboard())
        action.setEnabled(bool(QApplication.clipboard().text()))
        menu.addSeparator()
        action = menu.addAction("删除选中", lambda: self._delete_selection())
        action.setEnabled(has_sel)
        action = menu.addAction("全选", lambda: self.select_all())
        action.setEnabled(bool(self.text))
        menu.exec(event.globalPos())

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._selecting:
            self._selecting = False
            if self._selection() is None:
                self._sel_anchor = None
                self._sel_focus = None
            self.update()
        super().mouseReleaseEvent(event)

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            if delta != 0:
                self._zoom = max(0.55, min(2.2, self._zoom * (1.06 if delta > 0 else 0.94)))
                self._clamp_scroll()
                if not self._reading_mode:
                    self._ensure_caret_visible(animate=False)
                self.update()
            event.accept()
            return
        if not self.layout or delta == 0:
            event.ignore()
            return
        if self._view_mode == "single" and self._max_scroll() <= 0:
            step = -1 if delta > 0 else 1
            page = max(0, min(len(self.layout.pages) - 1, self.layout.caret(self.caret)[0] + step))
            self.goto_page(page)
        else:
            self._scroll_target = max(
                0.0,
                min(self._max_scroll(), self._scroll_target - delta * 0.9),
            )
            self._wake()
            if self._reading_mode:
                self._update_reading_page()
        event.accept()

    def keyPressEvent(self, event):
        key = event.key()
        mods = event.modifiers()
        ctrl = bool(mods & Qt.KeyboardModifier.ControlModifier)
        shift = bool(mods & Qt.KeyboardModifier.ShiftModifier)
        alt = bool(mods & Qt.KeyboardModifier.AltModifier)

        if key == Qt.Key.Key_F2:
            self.toggle_reading()
            return

        if self._reading_mode:
            if key == Qt.Key.Key_Escape:
                self.toggle_reading()
                return
            if ctrl and key == Qt.Key.Key_O:
                self.shelf_requested.emit()
                return
            if ctrl and key == Qt.Key.Key_B:
                self.toggle_preview()
                return
            if key in (Qt.Key.Key_PageDown, Qt.Key.Key_Down):
                self._scroll_target = min(self._max_scroll(), self._scroll_target + self.height() * 0.7)
                self._wake()
                return
            if key in (Qt.Key.Key_PageUp, Qt.Key.Key_Up):
                self._scroll_target = max(0.0, self._scroll_target - self.height() * 0.7)
                self._wake()
                return
            if key == Qt.Key.Key_Home:
                self._scroll_target = 0.0
                self._wake()
                return
            if key == Qt.Key.Key_End:
                self._scroll_target = self._max_scroll()
                self._wake()
                return
            return

        if key == Qt.Key.Key_Escape:
            if self.has_selection():
                self.clear_selection()
                return
            if self.font_picker.isVisible():
                self.font_picker.hide()
                return
            if self.picker.isVisible():
                self.picker.hide()
                return
            w = self.window()
            if w.isFullScreen():
                w.showMaximized()
            else:
                self.chrome.hide_now()
            return

        if key == Qt.Key.Key_F11:
            w = self.window()
            if w.isFullScreen():
                w.showMaximized()
            else:
                w.showFullScreen()
            return

        if ctrl:
            if key == Qt.Key.Key_C:
                self.copy_selection()
                return
            if key == Qt.Key.Key_X:
                self.cut_selection()
                return
            if key == Qt.Key.Key_V:
                self.paste_clipboard()
                return
            if key == Qt.Key.Key_A:
                self.select_all()
                return
            if key == Qt.Key.Key_F:
                self.show_find(False)
                return
            if key == Qt.Key.Key_H:
                self.show_find(True)
                return
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self.insert_text("\f")
                return
            if key == Qt.Key.Key_Home:
                self._set_caret(0)
                return
            if key == Qt.Key.Key_End:
                self._set_caret(len(self.text))
                return
            if key == Qt.Key.Key_Z and not shift:
                self.undo_action()
                return
            if (key == Qt.Key.Key_Z and shift) or key == Qt.Key.Key_Y:
                self.redo_action()
                return
            if key == Qt.Key.Key_S:
                self.save_now()
                self.show_toast("已保存")
                return
            if key == Qt.Key.Key_E:
                self.export_pdf()
                return
            if key == Qt.Key.Key_O:
                self.shelf_requested.emit()
                return
            if key == Qt.Key.Key_N:
                self.new_requested.emit()
                return
            if key == Qt.Key.Key_B:
                self.toggle_preview()
                return
            if key == Qt.Key.Key_Comma:
                self.settings_requested.emit()
                return
            if key == Qt.Key.Key_0:
                self._zoom = 1.0
                self.update()
                return
            if key == Qt.Key.Key_Plus or key == Qt.Key.Key_Equal:
                if shift:
                    self.cycle_font_size()
                else:
                    self._zoom = min(2.2, self._zoom * 1.06)
                    self.update()
                return
            if key == Qt.Key.Key_Minus:
                if shift:
                    self.cycle_font_size()
                else:
                    self._zoom = max(0.55, self._zoom * 0.94)
                    self.update()
                return
            if key == Qt.Key.Key_P and shift:
                self._toggle_paper_picker()
                return
            return

        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.insert_text("\n")
            return
        if key == Qt.Key.Key_Backspace:
            self.backspace()
            return
        if key == Qt.Key.Key_Delete:
            self.delete_forward()
            return
        if key == Qt.Key.Key_Tab:
            self.insert_text("    ")
            return
        if key == Qt.Key.Key_Left:
            if self._writing_mode == "vertical" and self.layout and self.engine:
                self._caret_move(
                    self.engine.horizontal_move(self.layout, self.caret, -1), shift
                )
            else:
                self._caret_move(self.caret - 1, shift)
            return
        if key == Qt.Key.Key_Right:
            if self._writing_mode == "vertical" and self.layout and self.engine:
                self._caret_move(
                    self.engine.horizontal_move(self.layout, self.caret, 1), shift
                )
            else:
                self._caret_move(self.caret + 1, shift)
            return
        if key == Qt.Key.Key_Up:
            assert self.layout and self.engine
            if self._writing_mode == "vertical":
                self._caret_move(self.caret - 1, shift)
            else:
                self._caret_move(
                    self.engine.vertical_move(self.layout, self.caret, -1), shift
                )
            return
        if key == Qt.Key.Key_Down:
            assert self.layout and self.engine
            if self._writing_mode == "vertical":
                self._caret_move(self.caret + 1, shift)
            else:
                self._caret_move(
                    self.engine.vertical_move(self.layout, self.caret, 1), shift
                )
            return
        if key == Qt.Key.Key_Home:
            assert self.layout
            line = self.layout.line_for_index(self.caret)
            self._caret_move(line.start if line else 0, shift)
            return
        if key == Qt.Key.Key_End:
            assert self.layout
            line = self.layout.line_for_index(self.caret)
            self._caret_move(line.end if line else len(self.text), shift)
            return
        if key == Qt.Key.Key_PageUp:
            assert self.layout and self.engine
            self._caret_move(
                self.engine.click_page_move(self.layout, self.caret, -1), shift
            )
            return
        if key == Qt.Key.Key_PageDown:
            assert self.layout and self.engine
            self._caret_move(
                self.engine.click_page_move(self.layout, self.caret, 1), shift
            )
            return

        text = event.text()
        if text and not alt and text.isprintable():
            self.insert_text(text)
            return
        super().keyPressEvent(event)

    # ------------------------------------------------------------------
    def inputMethodEvent(self, event):
        commit = event.commitString()
        preedit = event.preeditString()
        if commit:
            self.insert_text(commit)
        self._preedit = preedit
        self.update()

    def inputMethodQuery(self, query):
        if query == Qt.InputMethodQuery.ImEnabled:
            return True
        if query == Qt.InputMethodQuery.ImCursorRectangle:
            scale = self._page_scale()
            page, x, y = self.layout.caret(self.caret) if self.layout else (0, MARGIN_LEFT, 120)
            rect = self._page_rect(page)
            if rect is None:
                return QRect(0, 0, 2, 20)
            pt = rect.topLeft() + QPointF(x * scale, y * scale)
            h = max(16.0, self.font_px * scale)
            return QRect(int(pt.x()), int(pt.y() - h * 0.9), 2, int(h))
        if query == Qt.InputMethodQuery.ImHints:
            return Qt.InputMethodHint.ImhNone
        return super().inputMethodQuery(query)

    def focusInEvent(self, event):
        self._update_im()
        self._touch_activity()
        super().focusInEvent(event)

    def focusOutEvent(self, event):
        self._preedit = ""
        self.update()
        super().focusOutEvent(event)

    def closeEvent(self, event):
        self.save_now()
        super().closeEvent(event)
