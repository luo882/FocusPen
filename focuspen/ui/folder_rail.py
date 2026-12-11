"""书架左侧：全部 / 未分类 / 最近 / 文件夹 / 回收站。"""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QWidget

from .theme import ACCENT, INK, INK_SOFT, MUTED, ui_font

ROW_H = 32
SECTION_H = 26


@dataclass
class RailRow:
    key: str
    label: str
    kind: str
    count: int = 0
    y: float = 0.0


class FolderRail(QWidget):
    scope_changed = Signal(str)
    folder_menu_requested = Signal(str, QPoint)
    new_folder_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._scope = "all"
        self._folders: list[tuple[str, int]] = []
        self._counts = {"all": 0, "unfiled": 0, "recent": 0, "trash": 0}
        self._rows: list[RailRow] = []
        self._hover: str | None = None
        self._drop_target: str | None = None
        self._scroll = 0.0

    # ------------------------------------------------------------------
    def set_state(
        self,
        scope: str,
        folders: list[tuple[str, int]],
        counts: dict,
        recent_count: int = 0,
        trash_count: int = 0,
    ) -> None:
        self._scope = scope
        self._folders = list(folders)
        self._counts = {
            "all": int(counts.get("all", 0)),
            "unfiled": int(counts.get("unfiled", 0)),
            "trash": int(trash_count),
        }
        self._counts["recent"] = int(recent_count)
        self._layout_rows()
        self.update()

    def set_scope(self, scope: str) -> None:
        self._scope = scope
        self.update()

    def set_drop_target(self, target: str | None) -> None:
        if target == self._drop_target:
            return
        self._drop_target = target
        self.update()

    @staticmethod
    def folder_key(name: str) -> str:
        return f"folder:{name}"

    # ------------------------------------------------------------------
    def _layout_rows(self) -> None:
        y = 0.0
        rows: list[RailRow] = []
        y += SECTION_H
        rows.append(RailRow("all", "全部", "all", self._counts.get("all", 0), y))
        y += ROW_H
        rows.append(RailRow("unfiled", "未分类", "unfiled", self._counts.get("unfiled", 0), y))
        y += ROW_H
        rows.append(RailRow("recent", "最近", "recent", self._counts.get("recent", 0), y))
        y += ROW_H + 12
        y += SECTION_H
        for name, count in self._folders:
            rows.append(RailRow(self.folder_key(name), name, "folder", count, y))
            y += ROW_H
        rows.append(RailRow("new", "＋ 新建文件夹", "new", 0, y))
        y += ROW_H
        self._rows = rows
        self._content_h = y

    def _trash_row(self) -> RailRow:
        return RailRow(
            "trash",
            "回收站",
            "trash",
            self._counts.get("trash", 0),
            max(0.0, self.height() - ROW_H - 6),
        )

    def _all_rows(self) -> list[RailRow]:
        return self._rows + [self._trash_row()]

    def _row_at(self, pos: QPointF) -> RailRow | None:
        for row in self._rows:
            if QRectF(0, row.y - self._scroll, self.width(), ROW_H).contains(pos):
                return row
        trash = self._trash_row()
        if QRectF(0, trash.y, self.width(), ROW_H).contains(pos):
            return trash
        return None

    def drop_target(self, global_pos: QPoint) -> str | None:
        pos = QPointF(self.mapFromGlobal(global_pos))
        row = self._row_at(pos)
        if row is None:
            return None
        if row.kind == "folder":
            return row.label
        if row.kind == "unfiled":
            return ""
        return None

    # ------------------------------------------------------------------
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setClipRect(self.rect())

        p.setFont(ui_font(10))
        p.setPen(QColor(120, 112, 100, 190))
        p.drawText(QPointF(10, 16), "书 架")
        folder_label_y = 0.0
        label_drawn = False
        for row in self._rows:
            if row.kind == "folder" and not label_drawn:
                folder_label_y = row.y - self._scroll - 8
                p.setFont(ui_font(10))
                p.setPen(QColor(120, 112, 100, 190))
                p.drawText(QPointF(10, folder_label_y), "文 件 夹")
                label_drawn = True
                break
        if not self._folders:
            folder_label_y = self._rows[3].y - self._scroll - 8 if len(self._rows) > 3 else 0
            p.setFont(ui_font(10))
            p.setPen(QColor(120, 112, 100, 190))
            p.drawText(QPointF(10, folder_label_y), "文 件 夹")

        for row in self._rows:
            r = QRectF(2, row.y - self._scroll, self.width() - 4, ROW_H - 2)
            if r.bottom() < 0 or r.top() > self.height():
                continue
            self._paint_row(p, row, r)
        self._paint_row(
            p,
            self._trash_row(),
            QRectF(2, self._trash_row().y, self.width() - 4, ROW_H - 2),
        )
        p.end()

    def _paint_row(self, p: QPainter, row: RailRow, r: QRectF) -> None:
        selected = row.key == self._scope and row.kind != "new"
        hover = row.key == self._hover and row.kind != "new"
        drop = self._drop_target is not None and (
            (row.kind == "folder" and row.label == self._drop_target)
            or (row.kind == "unfiled" and self._drop_target == "")
        )
        if selected:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(92, 72, 48, 22))
            p.drawRoundedRect(r, 6, 6)
            p.setPen(QPen(QColor(154, 112, 66, 200), 2.0))
            p.drawLine(QPointF(r.left() + 5, r.top() + 8), QPointF(r.left() + 5, r.bottom() - 8))
        elif hover or drop:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(92, 72, 48, 12 if hover else 20))
            p.drawRoundedRect(r, 6, 6)
        if drop:
            p.setPen(QPen(QColor(ACCENT), 1.2, Qt.PenStyle.DashLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), 6, 6)

        color = QColor(INK) if selected else QColor(INK_SOFT if (hover or drop) else "#57534B")
        if row.kind == "new":
            color = QColor(MUTED)
        self._paint_icon(p, row.kind, QRectF(r.left() + 10, r.center().y() - 8, 16, 16), color)

        p.setFont(ui_font(12))
        p.setPen(color)
        fm = QFontMetrics(p.font())
        label = fm.elidedText(row.label, Qt.TextElideMode.ElideRight, int(r.width()) - 74)
        p.drawText(
            QRectF(r.left() + 34, r.top(), r.width() - 74, r.height()),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            label,
        )
        if row.kind != "new" and row.count:
            p.setFont(ui_font(10))
            p.setPen(QColor(140, 132, 120, 210))
            p.drawText(
                QRectF(r.right() - 42, r.top(), 32, r.height()),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                str(row.count),
            )

    def _paint_icon(self, p: QPainter, kind: str, r: QRectF, color: QColor) -> None:
        p.save()
        p.setPen(QPen(color, 1.2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        if kind in ("all", "folder"):
            if kind == "folder":
                p.drawRoundedRect(r.adjusted(0.5, 3.5, -0.5, -1.5), 2, 2)
                p.drawLine(QPointF(r.left() + 2, r.top() + 4), QPointF(r.left() + 6, r.top() + 4))
                p.drawLine(QPointF(r.left() + 6, r.top() + 4), QPointF(r.left() + 7.5, r.top() + 6.5))
            else:
                p.drawRoundedRect(r.adjusted(1, 2, -1, -2), 2, 2)
        elif kind == "unfiled":
            p.drawRoundedRect(QRectF(r.left() + 1, r.top() + 1, r.width() - 2, r.height() - 2), 1, 1)
            p.drawLine(QPointF(r.left() + 5, r.top() + 6), QPointF(r.right() - 4, r.top() + 6))
        elif kind == "recent":
            p.drawEllipse(r.adjusted(1, 1, -1, -1))
            p.drawLine(QPointF(r.center().x(), r.center().y()), QPointF(r.center().x(), r.top() + 4))
            p.drawLine(
                QPointF(r.center().x(), r.center().y()),
                QPointF(r.center().x() + 4, r.center().y() + 2),
            )
        elif kind == "trash":
            p.drawLine(QPointF(r.left() + 3, r.top() + 4), QPointF(r.right() - 3, r.top() + 4))
            p.drawRoundedRect(QRectF(r.left() + 4, r.top() + 4, r.width() - 8, r.height() - 5), 1, 1)
            p.drawLine(QPointF(r.left() + 6, r.top() + 2), QPointF(r.right() - 6, r.top() + 2))
        p.restore()

    # ------------------------------------------------------------------
    def mouseMoveEvent(self, event):
        row = self._row_at(event.position())
        self._hover = row.key if row else None
        self.setCursor(
            Qt.CursorShape.PointingHandCursor
            if row and row.kind != "new"
            else (Qt.CursorShape.PointingHandCursor if row else Qt.CursorShape.ArrowCursor)
        )
        self.update()

    def leaveEvent(self, event):
        self._hover = None
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        row = self._row_at(event.position())
        if row is None:
            return
        if row.kind == "new":
            self.new_folder_requested.emit()
            return
        self._scope = row.key
        self.update()
        self.scope_changed.emit(row.key)

    def contextMenuEvent(self, event):
        row = self._row_at(QPointF(event.pos()))
        if row is not None and row.kind == "folder":
            self.folder_menu_requested.emit(row.label, event.globalPos())

    def wheelEvent(self, event):
        overflow = self._content_h - (self.height() - ROW_H - 6)
        if overflow > 0:
            self._scroll -= event.angleDelta().y() / 120.0 * 40.0
            self._scroll = max(0.0, min(overflow, self._scroll))
            self.update()
        event.accept()
