"""真实 Windows 平台下启动一次，抓图并退出（验证无边框窗口与系统字体）。"""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TMP = ROOT / "build_tools" / "_real_env"
if TMP.exists():
    shutil.rmtree(TMP)
TMP.mkdir(parents=True, exist_ok=True)
os.environ["FOCUSPEN_DOCS"] = str(TMP / "docs")
os.environ["FOCUSPEN_DATA"] = str(TMP / "data")

sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from focuspen.ui.fonts import BOOK  # noqa: E402
from focuspen.ui.theme import QSS, ui_font  # noqa: E402

app = QApplication(sys.argv)
app.setStyle("Fusion")
BOOK.load()
app.setFont(ui_font(13))
app.setStyleSheet(QSS)

from focuspen.core import storage  # noqa: E402
from focuspen.core.model import PenDocument  # noqa: E402
from focuspen.ui.main_window import MainWindow  # noqa: E402

doc = PenDocument(
    title="真实窗口测试",
    text="这是真实 Windows 平台下的一次检查。\n字体会用系统字体，纸张是横线本。",
    pages=2,
)
storage.save(doc)

win = MainWindow()
win.showMaximized()
win.open_document(doc)


def type_more():
    win.editor.insert_text("真实窗口里的逐字书写测试。")


def shoot():
    win.grab().save(str(ROOT / "build_tools" / "shots" / "real_window.png"))
    print("maximized", win.isMaximized(), "size", win.width(), win.height())
    print("text", win.editor.text)
    app.quit()


QTimer.singleShot(700, type_more)
QTimer.singleShot(2200, shoot)
sys.exit(app.exec())
