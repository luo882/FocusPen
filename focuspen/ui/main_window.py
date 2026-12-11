"""主窗口：书架 / 写作，无系统边框。"""
from __future__ import annotations

import ctypes
import ctypes.wintypes
import sys
from pathlib import Path

from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import QApplication, QMainWindow, QStackedWidget, QWidget

from ..config import APP_NAME, asset_path
from ..core import storage
from ..core.model import PenDocument
from ..settings import Settings
from .editor import EditorWidget
from .shelf import ShelfWidget
from .theme import build_qss, set_ui_scale, ui_font, ui_scale

# Windows hit-test 返回值
HT_CLIENT = 1
HT_CAPTION = 2
HT_LEFT = 10
HT_RIGHT = 11
HT_TOP = 12
HT_TOPLEFT = 13
HT_TOPRIGHT = 14
HT_BOTTOM = 15
HT_BOTTOMLEFT = 16
HT_BOTTOMRIGHT = 17


class MainWindow(QMainWindow):
    def __init__(self, settings: Settings | None = None):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        icon_path = asset_path("icon.ico")
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setMinimumSize(920, 700)
        self.resize(1280, 860)
        self._resize_style_ready = False
        self.settings = settings or Settings()
        set_ui_scale(self.settings.get("ui_scale", 1.0))
        self._ui_scale = ui_scale()

        self.stack = QStackedWidget(self)
        self.setCentralWidget(self.stack)
        self.shelf = ShelfWidget(self, self.settings)
        self.editor = EditorWidget(self, self.settings)
        self.stack.addWidget(self.shelf)
        self.stack.addWidget(self.editor)

        from .settings_overlay import SettingsOverlay

        self.settings_overlay = SettingsOverlay(self.settings, self)
        self.settings_overlay.changed.connect(self._on_settings_changed)
        self.settings_overlay.reading_requested.connect(self.editor.toggle_reading)
        self.settings_overlay.writing_mode_requested.connect(
            self.editor.set_writing_mode
        )
        self.editor.settings_requested.connect(self.show_settings)
        self.shelf.settings_requested.connect(self.show_settings)
        self._shortcut_settings = QShortcut(QKeySequence("Ctrl+,"), self)
        self._shortcut_settings.activated.connect(self.show_settings)

        self.shelf.open_requested.connect(self.open_document)
        self.shelf.create_requested.connect(self.create_document)
        self.shelf.new_requested.connect(self._on_new_request)
        self.editor.shelf_requested.connect(self.back_to_shelf)
        self.editor.new_requested.connect(self.show_new)
        self.editor.document_saved.connect(self._on_saved)
        self.editor.preview_visibility_changed.connect(self._on_preview_visibility)
        self.editor.set_preview_visible(
            bool(self.settings.get("preview_visible", True)), persist=False
        )

        self._restore_last()

    # ------------------------------------------------------------------
    def _restore_last(self) -> None:
        last = self.settings.get("last_doc")
        if last and Path(last).exists():
            try:
                doc = storage.load(Path(last))
                self.open_document(doc)
                return
            except Exception:
                pass
        self.stack.setCurrentWidget(self.shelf)
        self.shelf.setFocus()
        if storage.list_documents():
            self.shelf.reload()
        else:
            self.shelf.reload()
            self.shelf.open_new()

    def open_path(self, path: Path | str) -> None:
        try:
            doc = storage.load(Path(path))
        except Exception:
            return
        self.open_document(doc)

    def open_document(self, doc: PenDocument) -> None:
        self.editor.load_document(doc)
        self.stack.setCurrentWidget(self.editor)
        self.editor.setFocus()
        if doc.path:
            self.settings.set("last_doc", str(doc.path))
            self.shelf.note_recent(doc.path)

    def _on_saved(self, doc: PenDocument) -> None:
        if doc.path:
            self.settings.set("last_doc", str(doc.path))
            self.shelf.note_recent(doc.path)

    def _on_preview_visibility(self, visible: bool) -> None:
        self.settings.set("preview_visible", bool(visible))

    def show_settings(self) -> None:
        self.settings_overlay.current_writing_mode = (
            self.editor.doc.writing_mode if self.editor.doc is not None else None
        )
        self.settings_overlay.open()

    def _on_settings_changed(self) -> None:
        self._apply_ui_scale()
        self.editor.reload_settings()

    def _apply_ui_scale(self) -> None:
        value = float(self.settings.get("ui_scale", 1.0) or 1.0)
        if abs(value - self._ui_scale) < 1e-6:
            return
        set_ui_scale(value)
        self._ui_scale = ui_scale()
        app = QApplication.instance()
        if app is not None:
            app.setFont(ui_font(13))
            app.setStyleSheet(build_qss())
        self.shelf.apply_ui_scale()
        self.settings_overlay.apply_ui_scale()
        self.editor.apply_ui_scale()
        for widget in self.findChildren(QWidget):
            widget.update()
        self.update()

    def resizeEvent(self, event):
        if hasattr(self, "settings_overlay") and self.settings_overlay.isVisible():
            self.settings_overlay.setGeometry(self.rect())
        super().resizeEvent(event)

    def create_document(
        self,
        title: str,
        pages: int,
        paper: str,
        font: str,
        size: str,
        folder: str = "",
        writing_mode: str | None = None,
    ) -> None:
        mode = writing_mode or str(self.settings.get("writing_default", "horizontal"))
        doc = storage.new_document(title, pages, paper, font, size, folder, mode)
        storage.save(doc)
        self.shelf.reload()
        self.open_document(doc)

    def _leave_editor(self) -> None:
        self.editor.save_now()
        self.editor.detach_document()

    def show_new(self) -> None:
        self._leave_editor()
        self.stack.setCurrentWidget(self.shelf)
        self.shelf.reload()
        self.shelf.open_new()
        self.shelf.setFocus()

    def _on_new_request(self) -> None:
        self._leave_editor()
        self.stack.setCurrentWidget(self.shelf)
        self.shelf.setFocus()

    def back_to_shelf(self) -> None:
        self._leave_editor()
        self.shelf.reload()
        self.stack.setCurrentWidget(self.shelf)
        self.shelf.setFocus()

    def closeEvent(self, event):
        if self.editor.doc is not None:
            self.editor.save_now()
        self.editor.audio.shutdown()
        self.settings.save()
        super().closeEvent(event)

    # ------------------------------------------------------------------
    def showEvent(self, event):
        super().showEvent(event)
        if sys.platform == "win32" and not self._resize_style_ready:
            try:
                u = ctypes.windll.user32
                hwnd = int(self.winId())
                GWL_STYLE = -16
                WS_THICKFRAME = 0x00040000
                style = u.GetWindowLongW(hwnd, GWL_STYLE)
                u.SetWindowLongW(hwnd, GWL_STYLE, style | WS_THICKFRAME)
                u.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0020 | 0x0002 | 0x0001 | 0x0004)
                self._resize_style_ready = True
            except Exception:
                pass

    def nativeEvent(self, eventType, message):
        if sys.platform == "win32" and not self.isFullScreen():
            try:
                if bytes(eventType) == b"windows_generic_MSG":
                    msg = ctypes.wintypes.MSG.from_address(int(message))
                    if msg.message == 0x0084:  # WM_NCHITTEST
                        local = self.mapFromGlobal(QPoint(msg.pt.x, msg.pt.y))
                        w, h = self.width(), self.height()
                        b = 7
                        if not self.isMaximized():
                            left = local.x() <= b
                            right = local.x() >= w - b
                            top = local.y() <= b
                            bottom = local.y() >= h - b
                            if top and left:
                                return True, HT_TOPLEFT
                            if top and right:
                                return True, HT_TOPRIGHT
                            if bottom and left:
                                return True, HT_BOTTOMLEFT
                            if bottom and right:
                                return True, HT_BOTTOMRIGHT
                            if left:
                                return True, HT_LEFT
                            if right:
                                return True, HT_RIGHT
                            if top:
                                return True, HT_TOP
                            if bottom:
                                return True, HT_BOTTOM
                        if local.y() <= 7:
                            return True, HT_CAPTION
            except Exception:
                pass
        return super().nativeEvent(eventType, message)
