"""应用入口。"""
from __future__ import annotations

import json
import sys
import traceback
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtWidgets import QApplication

from .config import APP_NAME, ORG, VERSION, asset_path, data_dir
from .settings import Settings
from .ui.fonts import BOOK
from .ui.main_window import MainWindow
from .ui.theme import build_qss, set_ui_scale, ui_font


def _install_excepthook() -> None:
    def hook(exc_type, exc, tb):
        try:
            log = data_dir() / "error.log"
            with log.open("a", encoding="utf-8") as fh:
                fh.write("----\n")
                traceback.print_exception(exc_type, exc, tb, file=fh)
        except Exception:
            pass
        sys.__excepthook__(exc_type, exc, tb)

    sys.excepthook = hook


def main() -> int:
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setOrganizationName(ORG)
    app.setApplicationVersion(VERSION)
    app.setStyle("Fusion")

    BOOK.load()
    icon = asset_path("icon.ico")
    if icon.exists():
        app.setWindowIcon(QIcon(str(icon)))

    settings = Settings()
    set_ui_scale(settings.get("ui_scale", 1.0))
    app.setFont(ui_font(13))
    app.setStyleSheet(build_qss())

    _install_excepthook()

    if "--selftest" in sys.argv:
        from .core.strokes import STROKES

        info = {
            "families": BOOK.families,
            "icon": icon.exists(),
            "fonts": {
                p.name: p.exists()
                for p in sorted(asset_path("fonts").glob("*.ttf"))
            },
            "stroke_data": STROKES.has("永"),
            "frozen": bool(getattr(sys, "frozen", False)),
        }
        (data_dir() / "selftest.json").write_text(
            json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8"
        )
        return 0

    if "--smoke" in sys.argv:
        win = MainWindow(settings)
        win.resize(1280, 860)
        win.show()

        def _smoke_done():
            win.shelf.reload()
            info = {
                "shelf_docs": len(win.shelf.docs),
                "grid_items": len(win.shelf.grid.items),
                "folders": [name for name, _ in win.shelf._folder_counts()],
                "view": win.shelf.view_mode,
                "ui_scale": win._ui_scale,
                "search_height": win.shelf.search.height(),
                "frozen": bool(getattr(sys, "frozen", False)),
            }
            (data_dir() / "smoke.json").write_text(
                json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8"
            )
            app.quit()

        QTimer.singleShot(900, _smoke_done)
        return app.exec()

    win = MainWindow(settings)
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    if args:
        candidate = Path(args[0])
        if candidate.suffix.lower() == ".pen" and candidate.exists():
            win.open_path(candidate)
    win.showMaximized()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
