"""书架：文件夹、标签、搜索、封面网格与回收站。"""
from __future__ import annotations

import datetime as _dt
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QFont,
    QFontMetrics,
    QLinearGradient,
    QPainter,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QLineEdit,
    QMenu,
    QPushButton,
    QToolButton,
    QWidget,
)

from ..config import docs_dir
from ..core import storage
from ..core.model import PenDocument
from .folder_rail import FolderRail
from .fonts import BOOK
from .icons import icon_close, icon_gear, icon_maximize, icon_minimize
from .newdoc import NewDocOverlay
from .shelf_dialogs import ConfirmDialog, NoticeDialog, TagEditorDialog, TextPromptDialog
from .shelf_grid import NotebookGrid, ShelfItem
from .theme import ACCENT, INK, INK_SOFT, MUTED, pxs, ui_font

MENU_QSS = """
QMenu {
    background: #FBF9F2;
    border: 1px solid rgba(0,0,0,0.16);
    padding: 6px;
    border-radius: 4px;
}
QMenu::item {
    padding: 6px 28px 6px 20px;
    border-radius: 4px;
    color: #3F3F46;
}
QMenu::item:selected {
    background: rgba(92, 72, 48, 0.12);
    color: #1C1C22;
}
QMenu::separator {
    height: 1px;
    background: rgba(0,0,0,0.10);
    margin: 5px 10px;
}
"""


class ShelfWidget(QWidget):
    open_requested = Signal(object)
    new_requested = Signal()
    create_requested = Signal(str, int, str, str, str, str)
    settings_requested = Signal()

    SORTS = (
        ("最近修改", "updated"),
        ("创建时间", "created"),
        ("书名", "title"),
        ("手动排序", "manual"),
    )

    def __init__(self, parent=None, settings=None):
        super().__init__(parent)
        self.settings = settings
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)

        self.docs: list[PenDocument] = []
        self.scope = "all"
        self.search_text = ""
        self.active_tags: set[str] = set()
        self.sort_key = str((settings.get("shelf_sort", "updated") if settings else "updated"))
        if self.sort_key not in {k for _, k in self.SORTS}:
            self.sort_key = "updated"
        self.view_mode = str((settings.get("shelf_view", "grid") if settings else "grid"))
        if self.view_mode not in ("grid", "list"):
            self.view_mode = "grid"

        self._pending_delete: str | None = None
        self._delete_timer = QTimer(self)
        self._delete_timer.setSingleShot(True)
        self._delete_timer.timeout.connect(self._clear_delete)

        self.overlay = NewDocOverlay(self, settings)
        self.overlay.create_requested.connect(self._overlay_created)

        self.rail = FolderRail(self)
        self.grid = NotebookGrid(self)
        self.grid.set_view(self.view_mode)
        self.rail.scope_changed.connect(self.set_scope)
        self.rail.new_folder_requested.connect(self._new_folder)
        self.rail.folder_menu_requested.connect(self._folder_menu)
        self.grid.open_requested.connect(self._open_key)
        self.grid.menu_requested.connect(self._show_menu)
        self.grid.selection_changed.connect(self._on_selection_changed)
        self.grid.drag_moved.connect(self._on_drag_moved)
        self.grid.drag_released.connect(self._on_drag_released)
        self.grid.rename_requested.connect(self._rename_current)
        self.grid.delete_requested.connect(self._delete_current)
        self.grid.blank_clicked.connect(self._clear_pending)

        self._build_toolbar()
        self._build_window_buttons()
        self.reload()

    # ------------------------------------------------------------------
    # 构建
    # ------------------------------------------------------------------
    def _build_toolbar(self) -> None:
        self.search = QLineEdit(self)
        self.search.setPlaceholderText("搜索本子…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._on_search)
        self.search.setFixedHeight(32)

        self.btn_tag = QToolButton(self)
        self.btn_tag.setText("标签")
        self.btn_tag.setToolTip("按标签筛选")
        self.btn_tag.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_tag.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.tag_menu = QMenu(self)
        self.tag_menu.setStyleSheet(MENU_QSS)
        self.tag_menu.aboutToShow.connect(self._fill_tag_menu)
        self.btn_tag.setMenu(self.tag_menu)
        self.btn_tag.setFixedHeight(32)

        self.sort = QComboBox(self)
        self.sort.setFixedHeight(32)
        for label, key in self.SORTS:
            self.sort.addItem(label, key)
        idx = self.sort.findData(self.sort_key)
        self.sort.setCurrentIndex(max(0, idx))
        self.sort.currentIndexChanged.connect(self._on_sort)
        self.sort.setStyleSheet(
            """
            QComboBox {
                background: rgba(250,246,237,170);
                border: 1px solid rgba(60,50,36,0.20);
                border-radius: 6px;
                padding: 3px 8px;
                color: #3F3F46;
            }
            QComboBox:hover { background: rgba(255,252,245,220); }
            QComboBox:disabled { color: rgba(80,76,68,110); background: rgba(250,246,237,90); }
            QComboBox::drop-down { border: none; width: 16px; }
            QComboBox QAbstractItemView {
                background: #FBF9F2;
                border: 1px solid rgba(0,0,0,0.16);
                selection-background-color: rgba(92,72,48,0.12);
                color: #3F3F46;
                outline: none;
            }
            """
        )

        self.btn_view = QToolButton(self)
        self.btn_view.setToolTip("切换网格 / 列表")
        self.btn_view.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_view.setFixedHeight(32)
        self.btn_view.clicked.connect(self._toggle_view)
        self._sync_view_button()

        self.btn_more = QToolButton(self)
        self.btn_more.setText("⋯")
        self.btn_more.setToolTip("更多")
        self.btn_more.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_more.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.btn_more.setFixedHeight(32)
        self.btn_more.setStyleSheet("QToolButton {font-size: 18px; padding: 0 6px;}")
        self.more_menu = QMenu(self)
        self.more_menu.setStyleSheet(MENU_QSS)
        self.more_menu.aboutToShow.connect(self._fill_more_menu)
        self.btn_more.setMenu(self.more_menu)

        self.btn_new = QPushButton("＋ 新建", self)
        self.btn_new.setObjectName("primary")
        self.btn_new.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_new.setFixedHeight(32)
        self.btn_new.setStyleSheet(
            "QPushButton {background: #2B2B30; color: #F7F4EC; border: none;"
            " border-radius: 6px; padding: 4px 16px; font-size: 12px;}"
            "QPushButton:hover {background: #3A3A41;}"
        )
        self.btn_new.clicked.connect(self._new_clicked)

    def _build_window_buttons(self) -> None:
        self._btn_settings = self._win_button(icon_gear(), "设置（Ctrl+,）")
        self._btn_min = self._win_button(icon_minimize(), "最小化")
        self._btn_max = self._win_button(icon_maximize(), "最大化 / 还原")
        self._btn_close = self._win_button(icon_close(), "关闭")
        self._btn_settings.clicked.connect(self.settings_requested)
        self._btn_min.clicked.connect(lambda: self.window().showMinimized())
        self._btn_max.clicked.connect(self._toggle_maximize)
        self._btn_close.clicked.connect(lambda: self.window().close())

    def _win_button(self, icon, tip: str) -> QToolButton:
        b = QToolButton(self)
        b.setIcon(icon)
        b.setIconSize(QSize(18, 18))
        b.setFixedSize(30, 30)
        b.setToolTip(tip)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        return b

    # ------------------------------------------------------------------
    # 数据
    # ------------------------------------------------------------------
    def reload(self) -> None:
        self.docs = storage.list_documents()
        if self.scope.startswith("folder:"):
            if self._scope_folder() not in storage.list_folders():
                self.scope = "all"
        self._refresh()

    def _refresh(self) -> None:
        self._clamp_scope()
        items = self._build_items()
        self.grid.trash_mode = self.scope == "trash"
        self.grid.manual_mode = (
            self.sort_key == "manual"
            and not self.search_text
            and not self.active_tags
            and self.scope != "trash"
        )
        self.grid.set_items(items)
        self.grid._clamp_scroll()

        folders = self._folder_counts()
        counts = {
            "all": len(self.docs),
            "unfiled": sum(1 for d in self.docs if not d.folder),
        }
        trash_count = self._trash_count()
        recent_count = len(self._recent_docs())
        self.rail.set_state(self.scope, folders, counts, recent_count, trash_count)
        self._update_empty_hint()
        in_trash = self.scope == "trash"
        self.btn_new.setVisible(not in_trash)
        self.sort.setEnabled(not in_trash)
        self.btn_tag.setEnabled(not in_trash)
        self.update()

    def _trash_count(self) -> int:
        return len(storage.list_trash())

    def _folder_counts(self) -> list[tuple[str, int]]:
        counts: dict[str, int] = {}
        for d in self.docs:
            if d.folder:
                counts[d.folder] = counts.get(d.folder, 0) + 1
        for name in storage.list_folders():
            counts.setdefault(name, 0)
        return sorted(counts.items(), key=lambda kv: kv[0])

    def _recent_docs(self) -> list[PenDocument]:
        paths = self.settings.get("recent_docs", []) if self.settings else []
        by_path = {str(d.path): d for d in self.docs if d.path}
        out: list[PenDocument] = []
        seen: set[str] = set()
        for p in paths or []:
            doc = by_path.get(str(p))
            if doc is not None and doc.id not in seen:
                out.append(doc)
                seen.add(doc.id)
            if len(out) >= 20:
                break
        return out

    def _scoped_docs(self) -> list[PenDocument]:
        if self.scope == "trash":
            return []
        if self.scope == "recent":
            docs = self._recent_docs()
        elif self.scope == "unfiled":
            docs = [d for d in self.docs if not d.folder]
        elif self.scope.startswith("folder:"):
            folder = self._scope_folder()
            docs = [d for d in self.docs if d.folder == folder]
        else:
            docs = list(self.docs)

        query = self.search_text.strip().lower()
        if query:
            docs = [
                d
                for d in docs
                if query in (d.title or "").lower()
                or query in (d.text or "").lower()
                or any(query in t.lower() for t in d.tags)
            ]
        if self.active_tags:
            docs = [d for d in docs if self.active_tags.issubset(set(d.tags))]
        if self.scope == "recent":
            return docs
        return storage.sort_documents(docs, self.sort_key)

    def _build_items(self) -> list[ShelfItem]:
        if self.scope == "trash":
            items: list[ShelfItem] = []
            query = self.search_text.strip().lower()
            for e in storage.list_trash():
                if query and query not in e["title"].lower():
                    continue
                original = Path(str(e["original"] or ""))
                folder = "" if original.parent.as_posix() in ("", ".") else original.parent.as_posix()
                items.append(
                    ShelfItem(
                        key=e["entry"],
                        title=e["title"],
                        snippet="",
                        tags=[],
                        pages=e["pages"],
                        meta=self._short_stamp(e["deleted"]),
                        paper="blank",
                        font="wenkai",
                        trash=True,
                        subtitle=folder or "未分类",
                    )
                )
            return items
        return [
            ShelfItem(
                key=d.id,
                title=d.title,
                snippet=d.snippet,
                tags=list(d.tags),
                pages=d.pages,
                meta=self._short_stamp(d.updated),
                paper=d.paper,
                font=d.font,
                pinned=d.pinned,
                subtitle=d.folder,
            )
            for d in self._scoped_docs()
        ]

    def _update_empty_hint(self) -> None:
        if self.scope == "trash":
            self.grid.set_empty("回收站是空的", "删除的本子会在这里保留 30 天")
        elif self.search_text:
            self.grid.set_empty("没有找到", "换个词试试，或按 Esc 清除搜索")
        elif self.active_tags:
            self.grid.set_empty("没有符合标签的本子", "换一组标签，或清除筛选")
        elif self.scope.startswith("folder:"):
            self.grid.set_empty("这个文件夹还是空的", "把本子拖到这里，或按 N 新建")
        elif self.scope == "recent":
            self.grid.set_empty("最近还没有打开过本子", "打开一本，它就会出现在这里")
        elif self.scope == "unfiled":
            self.grid.set_empty("未分类里没有本子", "新建一本，或从文件夹里拖回来")
        else:
            self.grid.set_empty("还没有本子", "按 N 开始第一本")

    # ------------------------------------------------------------------
    # 工具条
    # ------------------------------------------------------------------
    def _on_search(self, text: str) -> None:
        self.search_text = text
        self._refresh()
        self.grid.reset_scroll()

    def _on_sort(self, index: int) -> None:
        key = self.sort.itemData(index)
        if key:
            self.sort_key = str(key)
            if self.settings:
                self.settings.set("shelf_sort", self.sort_key)
            self._refresh()
            self.grid.reset_scroll()

    def _toggle_view(self) -> None:
        self.view_mode = "list" if self.view_mode == "grid" else "grid"
        self.grid.set_view(self.view_mode)
        if self.settings:
            self.settings.set("shelf_view", self.view_mode)
        self._sync_view_button()
        self._refresh()

    def _sync_view_button(self) -> None:
        self.btn_view.setText("列表" if self.view_mode == "grid" else "网格")
        self.btn_view.setToolTip("切换到列表视图" if self.view_mode == "grid" else "切换到网格视图")

    def _fill_tag_menu(self) -> None:
        self.tag_menu.clear()
        tags = self._all_tags()
        if not tags:
            action = self.tag_menu.addAction("还没有标签")
            action.setEnabled(False)
            return
        for tag in tags:
            action = self.tag_menu.addAction(tag)
            action.setCheckable(True)
            action.setChecked(tag in self.active_tags)
            action.triggered.connect(lambda checked=False, t=tag: self._toggle_tag(t))
        if self.active_tags:
            self.tag_menu.addSeparator()
            self.tag_menu.addAction("清除标签筛选", self._clear_tags)

    def _all_tags(self) -> list[str]:
        tags: dict[str, int] = {}
        for d in self.docs:
            for tag in d.tags:
                tags[tag] = tags.get(tag, 0) + 1
        return [t for t, _ in sorted(tags.items(), key=lambda kv: (-kv[1], kv[0]))]

    def _toggle_tag(self, tag: str) -> None:
        if tag in self.active_tags:
            self.active_tags.discard(tag)
        else:
            self.active_tags.add(tag)
        self.btn_tag.setText(f"标签·{len(self.active_tags)}" if self.active_tags else "标签")
        self._refresh()
        self.grid.reset_scroll()

    def _clear_tags(self) -> None:
        self.active_tags.clear()
        self.btn_tag.setText("标签")
        self._refresh()
        self.grid.reset_scroll()

    def _fill_more_menu(self) -> None:
        self.more_menu.clear()
        self.more_menu.addAction("导入 .pen…", self._import_doc)
        self.more_menu.addAction("导出整库…", self._export_library)
        self.more_menu.addAction("打开文稿文件夹", self._open_docs_dir)
        self.more_menu.addSeparator()
        action = self.more_menu.addAction(
            f"清空回收站（{self._trash_count()}）", self._empty_trash
        )
        action.setEnabled(self._trash_count() > 0)

    # ------------------------------------------------------------------
    # 作用域 / 标签
    # ------------------------------------------------------------------
    def _scope_folder(self) -> str:
        return self.scope.split("folder:", 1)[1] if self.scope.startswith("folder:") else ""

    def _clamp_scope(self) -> None:
        if self.scope == "trash":
            return
        if self.scope.startswith("folder:"):
            if self._scope_folder() not in storage.list_folders():
                self.scope = "all"

    def set_scope(self, scope: str) -> None:
        self.scope = scope
        self._pending_delete = None
        self.grid.clear_selection()
        if scope == "trash":
            storage.purge_old(30)
        self.rail.set_scope(scope)
        self._refresh()
        self.grid.reset_scroll()

    # ------------------------------------------------------------------
    # 打开 / 选择 / 删除
    # ------------------------------------------------------------------
    def _doc_by_key(self, key: str) -> PenDocument | None:
        return next((d for d in self.docs if d.id == key), None)

    def _open_key(self, key: str) -> None:
        if self.scope == "trash":
            return
        doc = self._doc_by_key(key)
        if doc is None:
            return
        self.note_recent(doc.path)
        self.open_requested.emit(doc)

    def _on_selection_changed(self) -> None:
        self._clear_pending()
        self.update()

    def _selected_docs(self) -> list[PenDocument]:
        keys = set(self.grid.selected_keys())
        return [d for d in self.docs if d.id in keys]

    def _delete_current(self) -> None:
        if self.scope == "trash":
            self._purge_selected()
            return
        selected = self._selected_docs()
        if not selected:
            return
        if len(selected) > 1:
            self._trash_docs(selected)
            return
        doc = selected[0]
        if self._pending_delete == doc.id:
            self._trash_docs([doc])
            self._clear_delete()
        else:
            self._pending_delete = doc.id
            self._delete_timer.start(4000)
            self.update()

    def _clear_pending(self) -> None:
        self._pending_delete = None
        self.update()

    def _clear_delete(self) -> None:
        self._pending_delete = None
        self.update()

    def _trash_docs(self, docs: list[PenDocument]) -> None:
        if not docs:
            return
        if len(docs) == 1:
            text = f"「{docs[0].title}」会移到回收站，30 天内可以恢复。"
        else:
            text = f"这 {len(docs)} 本会移到回收站，30 天内可以恢复。"
        if not ConfirmDialog.ask(self, "移入回收站", text, "删除", danger=True):
            return
        moved = 0
        for doc in docs:
            old = str(doc.path) if doc.path else ""
            if storage.trash(doc):
                moved += 1
                self._remove_recent(old)
                self._remove_last(old)
        self.reload()
        if moved:
            self.grid.clear_selection()

    def _purge_selected(self) -> None:
        keys = self.grid.selected_keys()
        if not keys:
            return
        text = (
            "彻底删除后无法恢复。"
            if len(keys) == 1
            else f"彻底删除这 {len(keys)} 本后无法恢复。"
        )
        if not ConfirmDialog.ask(self, "彻底删除", text, "彻底删除", danger=True):
            return
        for key in keys:
            storage.purge(key)
        self.reload()

    # ------------------------------------------------------------------
    # 重命名 / 标签 / 置顶 / 移动 / 副本
    # ------------------------------------------------------------------
    def _rename_current(self) -> None:
        if self.scope == "trash":
            return
        keys = self.grid.selected_keys()
        if not keys:
            return
        doc = self._doc_by_key(keys[0])
        if doc is None:
            return
        self._rename_doc(doc)

    def _rename_doc(self, doc: PenDocument) -> None:
        title = TextPromptDialog.ask(
            self,
            "改个名字",
            "书名会同时改文件名，历史版本跟着走。",
            doc.title,
            "书名",
            "保存",
        )
        if title is None:
            return
        title = title.strip()
        if not title or title == doc.title:
            return
        old = str(doc.path) if doc.path else ""
        storage.rename(doc, title)
        if doc.path:
            self._replace_recent(old, str(doc.path))
            self._replace_last(old, str(doc.path))
        self.reload()
        self.grid.select_only(doc.id)

    def _edit_tags(self, docs: list[PenDocument]) -> None:
        if not docs:
            return
        if len(docs) == 1:
            current = list(docs[0].tags)
            title = "标签"
        else:
            common = set(docs[0].tags)
            for d in docs[1:]:
                common &= set(d.tags)
            current = [t for t in docs[0].tags if t in common]
            title = f"批量标签（{len(docs)} 本）"
        tags = TagEditorDialog.ask(self, current, self._all_tags())
        if tags is None:
            return
        for doc in docs:
            doc.tags = list(tags)
            storage.save(doc)
        self._refresh()

    def _toggle_pin(self, doc: PenDocument) -> None:
        doc.pinned = not doc.pinned
        storage.save(doc)
        self._refresh()
        self.grid.select_only(doc.id)

    def _move_docs(self, docs: list[PenDocument], folder: str) -> None:
        if not docs:
            return
        for doc in docs:
            old = str(doc.path) if doc.path else ""
            if doc.path is not None and doc.folder == folder:
                continue
            storage.move(doc, folder)
            if doc.path:
                self._replace_recent(old, str(doc.path))
                self._replace_last(old, str(doc.path))
        self.reload()

    def _duplicate(self, doc: PenDocument) -> None:
        clone = storage.duplicate(doc)
        self.reload()
        if self.scope.startswith("folder:") and clone.folder != self._scope_folder():
            self.set_scope(FolderRail.folder_key(clone.folder) if clone.folder else "unfiled")
        else:
            self.grid.select_only(clone.id)

    def _open_docs_dir(self) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(docs_dir())))

    # ------------------------------------------------------------------
    # 最近
    # ------------------------------------------------------------------
    def note_recent(self, path) -> None:
        if not path or self.settings is None:
            return
        p = str(path)
        recent = [x for x in (self.settings.get("recent_docs", []) or []) if x != p]
        recent.insert(0, p)
        self.settings.set("recent_docs", recent[:12])

    def _remove_recent(self, path: str) -> None:
        if not path or self.settings is None:
            return
        recent = [x for x in (self.settings.get("recent_docs", []) or []) if x != path]
        self.settings.set("recent_docs", recent)

    def _replace_recent(self, old: str, new: str) -> None:
        if self.settings is None:
            return
        recent = list(self.settings.get("recent_docs", []) or [])
        recent = [new if x == old else x for x in recent]
        seen: set[str] = set()
        out: list[str] = []
        for x in recent:
            if x not in seen:
                out.append(x)
                seen.add(x)
        self.settings.set("recent_docs", out[:12])

    def _replace_last(self, old: str, new: str) -> None:
        if self.settings and old and new and self.settings.get("last_doc") == old:
            self.settings.set("last_doc", new)

    def _remove_last(self, old: str) -> None:
        if self.settings and old and self.settings.get("last_doc") == old:
            self.settings.set("last_doc", None)

    # ------------------------------------------------------------------
    # 拖拽
    # ------------------------------------------------------------------
    def _on_drag_moved(self, global_pos) -> None:
        target = self.rail.drop_target(global_pos)
        self.rail.set_drop_target(target)
        if target is not None:
            self.grid.setCursor(Qt.CursorShape.DragCopyCursor)

    def _on_drag_released(self, global_pos, keys, index) -> None:
        target = self.rail.drop_target(global_pos)
        self.rail.set_drop_target(None)
        self.grid.setCursor(Qt.CursorShape.PointingHandCursor)
        if target is not None:
            docs = [self._doc_by_key(k) for k in keys]
            docs = [d for d in docs if d is not None]
            self._move_docs(docs, target)
            return
        if self.grid.manual_mode and index >= 0 and self.scope != "trash":
            self._reorder(keys, index)

    def _reorder(self, keys: list[str], index: int) -> None:
        order = [it.key for it in self.grid.items]
        moving = [k for k in order if k in set(keys)]
        if not moving:
            return
        rest = [k for k in order if k not in set(keys)]
        before = sum(1 for k in order[:index] if k in set(keys))
        pos = max(0, min(len(rest), index - before))
        new_order = rest[:pos] + moving + rest[pos:]
        if new_order == order:
            return
        changed = False
        for i, key in enumerate(new_order):
            doc = self._doc_by_key(key)
            if doc is None:
                continue
            value = float(i + 1)
            if abs(doc.order - value) > 1e-9:
                doc.order = value
                storage.save(doc, backup=False, touch=False)
                changed = True
        if changed:
            self._refresh()

    # ------------------------------------------------------------------
    # 菜单
    # ------------------------------------------------------------------
    def _menu(self) -> QMenu:
        menu = QMenu(self)
        menu.setStyleSheet(MENU_QSS)
        return menu

    def _folder_submenu(self, menu: QMenu, current: str, callback) -> None:
        sub = menu.addMenu("移动到")
        unfiled = sub.addAction("未分类")
        unfiled.setCheckable(True)
        unfiled.setChecked(not current)
        unfiled.triggered.connect(lambda: callback(""))
        folders = storage.list_folders()
        if folders:
            sub.addSeparator()
        for name in folders:
            action = sub.addAction(name)
            action.setCheckable(True)
            action.setChecked(name == current)
            action.triggered.connect(lambda checked=False, n=name: callback(n))

    def _build_trash_menu(self, keys: list[str]) -> QMenu:
        menu = self._menu()
        if len(keys) == 1:
            menu.addAction("恢复", lambda: self._restore_trash(keys))
        else:
            menu.addAction(f"恢复这 {len(keys)} 本", lambda: self._restore_trash(keys))
        menu.addAction("彻底删除", self._purge_selected)
        menu.addSeparator()
        action = menu.addAction(f"清空回收站（{self._trash_count()}）", self._empty_trash)
        action.setEnabled(self._trash_count() > 0)
        return menu

    def _build_docs_menu(self, docs: list[PenDocument]) -> QMenu:
        menu = self._menu()
        if len(docs) > 1:
            head = menu.addAction(f"已选 {len(docs)} 本")
            head.setEnabled(False)
            menu.addSeparator()
            self._folder_submenu(menu, docs[0].folder, lambda f: self._move_docs(docs, f))
            menu.addAction("批量编辑标签…", lambda: self._edit_tags(docs))
            menu.addSeparator()
            menu.addAction("批量删除（移到回收站）", lambda: self._trash_docs(docs))
            return menu

        doc = docs[0]
        menu.addAction("打开", lambda: self._open_key(doc.id))
        menu.addSeparator()
        menu.addAction("重命名…", lambda: self._rename_doc(doc))
        menu.addAction("编辑标签…", lambda: self._edit_tags([doc]))
        menu.addAction(
            "取消置顶" if doc.pinned else "置顶",
            lambda: self._toggle_pin(doc),
        )
        self._folder_submenu(menu, doc.folder, lambda f: self._move_docs([doc], f))
        menu.addSeparator()
        menu.addAction("另存副本", lambda: self._duplicate(doc))
        menu.addAction("删除（移到回收站）", lambda: self._trash_docs([doc]))
        return menu

    def _show_menu(self, key: str, global_pos) -> None:
        if self.scope == "trash":
            keys = self.grid.selected_keys() or [key]
            self._build_trash_menu(keys).exec(global_pos)
            return
        docs = self._selected_docs()
        if not docs:
            doc = self._doc_by_key(key)
            docs = [doc] if doc else []
        if not docs:
            return
        self._build_docs_menu(docs).exec(global_pos)

    def _build_folder_menu(self, name: str) -> QMenu:
        menu = self._menu()
        menu.addAction("重命名文件夹…", lambda: self._rename_folder(name))
        count = sum(1 for d in self.docs if d.folder == name)
        action = menu.addAction("删除文件夹", lambda: self._delete_folder(name))
        action.setEnabled(count == 0)
        return menu

    def _folder_menu(self, name: str, global_pos) -> None:
        self._build_folder_menu(name).exec(global_pos)

    # ------------------------------------------------------------------
    # 文件夹操作
    # ------------------------------------------------------------------
    def _new_folder(self) -> None:
        name = TextPromptDialog.ask(
            self,
            "新建文件夹",
            "文件夹会直接建在「文档\\专注记」里，可以把本子拖进去。",
            "",
            "例如：工作",
            "新建",
        )
        if not name:
            return
        try:
            folder = storage.create_folder(name)
        except Exception:
            NoticeDialog.show(self, "建不了", "已经有同名文件夹了，换一个名字吧。")
            return
        self.set_scope(FolderRail.folder_key(folder))

    def _rename_folder(self, name: str) -> None:
        new_name = TextPromptDialog.ask(
            self,
            "重命名文件夹",
            "本子不用动，文件夹和里面的本子会一起改名。",
            name,
            "文件夹名",
            "保存",
        )
        if not new_name or new_name.strip() == name:
            return
        try:
            folder = storage.rename_folder(name, new_name)
        except Exception:
            NoticeDialog.show(self, "改不了", "已经有同名文件夹，或者这个名字不能用。")
            return
        self._rewrite_paths_for_folder(name, folder)
        if self.scope == FolderRail.folder_key(name):
            self.scope = FolderRail.folder_key(folder)
        self.reload()

    def _rewrite_paths_for_folder(self, old: str, new: str) -> None:
        """文件夹改名后，最近打开与上次文稿的绝对路径跟着换。"""
        if self.settings is None:
            return
        old_root = docs_dir() / old
        new_root = docs_dir() / new

        def repl(value: str) -> str:
            try:
                rel = Path(value).relative_to(old_root)
            except (ValueError, OSError):
                return value
            return str(new_root / rel)

        recent = [repl(p) for p in (self.settings.get("recent_docs", []) or [])]
        self.settings.set("recent_docs", recent)
        last = self.settings.get("last_doc")
        if last:
            self.settings.set("last_doc", repl(last))

    def _delete_folder(self, name: str) -> None:
        count = sum(1 for d in self.docs if d.folder == name)
        if count:
            NoticeDialog.show(
                self,
                "文件夹还没空",
                f"里面还有 {count} 本。先把它们拖到「未分类」或别的文件夹，再删。",
            )
            return
        if not ConfirmDialog.ask(self, "删除文件夹", f"「{name}」是空的，可以删掉。", "删除", danger=True):
            return
        try:
            storage.delete_folder(name)
        except Exception:
            NoticeDialog.show(self, "删不了", "文件夹里还有东西，先清空再试。")
            return
        if self.scope == FolderRail.folder_key(name):
            self.scope = "all"
        self.reload()

    # ------------------------------------------------------------------
    # 回收站
    # ------------------------------------------------------------------
    def _restore_trash(self, keys: list[str]) -> None:
        restored = 0
        for key in keys:
            if storage.restore(key):
                restored += 1
        self.reload()
        if restored:
            self.grid.clear_selection()

    def _empty_trash(self) -> None:
        if self._trash_count() == 0:
            return
        if not ConfirmDialog.ask(
            self, "清空回收站", "回收站里的本子会被彻底删除，无法恢复。", "清空", danger=True
        ):
            return
        storage.empty_trash()
        self.reload()

    # ------------------------------------------------------------------
    # 导入 / 导出
    # ------------------------------------------------------------------
    def _import_doc(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "导入文稿", str(Path.home()), "专注记文稿 (*.pen)"
        )
        if not path:
            return
        folder = self._scope_folder() if self.scope.startswith("folder:") else ""
        try:
            doc = storage.import_document(Path(path), folder=folder)
        except Exception:
            NoticeDialog.show(self, "导入失败", "这个文件不像是专注记的 .pen 文稿。")
            return
        self.reload()
        if self.scope not in ("all", "unfiled", "recent", "trash") and doc.folder != self._scope_folder():
            self.set_scope("all")
        else:
            self.grid.select_only(doc.id)

    def _export_library(self) -> None:
        dest = QFileDialog.getExistingDirectory(
            self, "导出整库到…", str(Path.home() / "Desktop")
        )
        if not dest:
            return
        try:
            count = storage.export_library(Path(dest) / "专注记-备份")
        except Exception:
            NoticeDialog.show(self, "导出失败", "目标文件夹不可写，换一个位置试试。")
            return
        NoticeDialog.show(
            self,
            "导出完成",
            f"已导出 {count} 本到：\n{Path(dest) / '专注记-备份'}",
        )

    # ------------------------------------------------------------------
    # 新建
    # ------------------------------------------------------------------
    def _new_clicked(self) -> None:
        self.new_requested.emit()
        self.open_new()

    def open_new(self) -> None:
        self.overlay.setGeometry(self.rect())
        self.overlay.open()

    def _overlay_created(self, title, pages, paper, font, size) -> None:
        folder = self._scope_folder() if self.scope.startswith("folder:") else ""
        self.create_requested.emit(title, int(pages), paper, font, size, folder)

    # ------------------------------------------------------------------
    # 事件
    # ------------------------------------------------------------------
    def resizeEvent(self, event):
        self._layout_widgets()
        self.overlay.setGeometry(self.rect())
        super().resizeEvent(event)

    def _layout_widgets(self) -> None:
        w = self.width()
        margin = 48 if w >= 1050 else 32
        rail_w = pxs(190 if w >= 1050 else 164)
        gap = 26 if w >= 1050 else 20
        y = 142
        h = pxs(32)
        for widget in (
            self.search,
            self.btn_tag,
            self.sort,
            self.btn_view,
            self.btn_more,
            self.btn_new,
        ):
            widget.setFixedHeight(h)
        top = y + h + pxs(18)
        bottom = self.height() - pxs(52)
        body_h = max(pxs(120), bottom - top)
        self.rail.setGeometry(margin, top, rail_w, body_h)
        gx = margin + rail_w + gap
        self.grid.setGeometry(gx, top, max(160, w - gx - margin), body_h)

        search_w = 196
        tag_w = pxs(86)
        new_w = pxs(96)
        more_w = pxs(32)
        view_w = pxs(84)
        sort_w = pxs(116)
        self.search.setGeometry(margin, y, search_w, h)
        self.btn_tag.setGeometry(margin + search_w + 8, y, tag_w, h)
        right = w - margin
        self.btn_new.setGeometry(right - new_w, y, new_w, h)
        self.btn_more.setGeometry(right - new_w - 6 - more_w, y, more_w, h)
        self.btn_view.setGeometry(
            right - new_w - more_w - view_w - 12, y, view_w, h
        )
        self.sort.setGeometry(
            right - new_w - more_w - view_w - sort_w - 18, y, sort_w, h
        )

        self._btn_settings.move(w - 142, 12)
        self._btn_min.move(w - 108, 12)
        self._btn_max.move(w - 74, 12)
        self._btn_close.move(w - 40, 12)

    def apply_ui_scale(self) -> None:
        self._layout_widgets()
        self.overlay.apply_ui_scale()
        self.grid.update()
        self.rail.update()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        bg = QLinearGradient(0, 0, 0, self.height())
        bg.setColorAt(0.0, QColor("#D5CFC3"))
        bg.setColorAt(1.0, QColor("#BFB8AA"))
        p.fillRect(self.rect(), bg)
        glow = QRadialGradient(
            QPointF(self.width() / 2, self.height() * 0.35),
            max(self.width(), self.height()) * 0.7,
        )
        glow.setColorAt(0.0, QColor(255, 249, 238, 36))
        glow.setColorAt(1.0, QColor(255, 249, 238, 0))
        p.fillRect(self.rect(), glow)

        x = 48 if self.width() >= 1050 else 32
        p.setFont(BOOK.make_font("wenkai", 40))
        p.setPen(QColor(INK))
        p.drawText(QPointF(x, 92), "专注记")
        p.setFont(self._ui(13))
        p.setPen(QColor(120, 112, 100, 220))
        p.drawText(QPointF(x + 2, 126), "只写字。")

        self._paint_status(p)
        p.end()

    def _paint_status(self, p: QPainter) -> None:
        total = len(self.grid.items)
        selected = len(self.grid.selected_keys())
        if self.scope == "trash":
            left = f"回收站 · {total} 本"
        elif self.scope.startswith("folder:"):
            left = f"{self._scope_folder()} · {total} 本"
        elif self.scope == "unfiled":
            left = f"未分类 · {total} 本"
        elif self.scope == "recent":
            left = f"最近 · {total} 本"
        else:
            left = f"全部 · {total} 本"
        if selected:
            left += f" · 已选 {selected} 本"
        x = 48 if self.width() >= 1050 else 32
        p.setFont(self._ui(11))
        p.setPen(QColor(110, 103, 92, 200))
        status_y = self.height() - pxs(32)
        status_h = pxs(22)
        p.drawText(
            QRectF(x, status_y, self.width() - x * 2, status_h),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            left,
        )

        if self._pending_delete:
            doc = next((d for d in self.docs if d.id == self._pending_delete), None)
            msg = f"再按一次 Delete 删除「{doc.title}」" if doc else ""
            p.setPen(QColor(150, 70, 62, 230))
        else:
            if self.scope == "trash":
                msg = "右键恢复或彻底删除 · Delete 彻底删除"
            elif self.grid.manual_mode:
                msg = "拖动卡片排序 · Ctrl/Shift 多选 · 拖到左侧文件夹可移动"
            else:
                msg = "双击打开 · 右键更多 · 拖到左侧文件夹 · Ctrl/Shift 多选"
            p.setPen(QColor(110, 103, 92, 190))
        p.setFont(self._ui(11))
        p.drawText(
            QRectF(x, status_y, self.width() - x * 2, status_h),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            msg,
        )

    def _ui(self, px: int) -> QFont:
        return ui_font(px)

    def _short_stamp(self, iso: str) -> str:
        try:
            dt = _dt.datetime.fromisoformat(iso)
            return f"{dt.month}月{dt.day}日"
        except Exception:
            return ""

    # ------------------------------------------------------------------
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and event.position().y() < 52:
            handle = self.window().windowHandle()
            if handle is not None:
                handle.startSystemMove()

    def keyPressEvent(self, event):
        key = event.key()
        if key == Qt.Key.Key_N and not (event.modifiers() & Qt.KeyboardModifier.ControlModifier):
            if self.scope != "trash":
                self._new_clicked()
            return
        if key == Qt.Key.Key_F and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.search.setFocus()
            self.search.selectAll()
            return
        if key == Qt.Key.Key_Escape:
            if self.overlay.isVisible():
                self.overlay.hide()
            elif self.search.text():
                self.search.clear()
            else:
                self.grid.clear_selection()
            return
        if key == Qt.Key.Key_F2:
            self._rename_current()
            return
        if key == Qt.Key.Key_Delete:
            self._delete_current()
            return
        super().keyPressEvent(event)

    def _toggle_maximize(self) -> None:
        w = self.window()
        if w.isMaximized() or w.isFullScreen():
            w.showNormal()
        else:
            w.showMaximized()
