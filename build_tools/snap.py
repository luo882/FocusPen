"""离屏截图，用于视觉自检。"""
from __future__ import annotations

import os
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "build_tools" / "shots"
SHOTS.mkdir(parents=True, exist_ok=True)
TMP = ROOT / "build_tools" / "_snap_env"
if TMP.exists():
    shutil.rmtree(TMP)
TMP.mkdir(parents=True, exist_ok=True)
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["FOCUSPEN_DOCS"] = str(TMP / "docs")
os.environ["FOCUSPEN_DATA"] = str(TMP / "data")

sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication  # noqa: E402
from PySide6.QtCore import QRect  # noqa: E402

app = QApplication([])
from focuspen.ui.fonts import BOOK  # noqa: E402
from focuspen.ui.theme import QSS  # noqa: E402

BOOK.load()
print("families:", BOOK.families)
app.setStyle("Fusion")
app.setStyleSheet(QSS)

from focuspen.core.model import PenDocument  # noqa: E402
from focuspen.core import storage  # noqa: E402

text = (
    "冬夜手记\n\n"
    "窗外很安静，只剩下风穿过树梢的声音。我坐下来，把纸铺平，"
    "让笔尖落在纸上的第一行。\n"
    "写字这件事，原本就只需要一张纸、一支笔，和一个不被打断的夜晚。\n\n"
    "今天的月亮很亮。\n"
)

doc = PenDocument(title="冬夜手记", text=text, pages=8, paper="ruled", font="wenkai", font_size="medium")
storage.save(doc)

from focuspen.ui.main_window import MainWindow  # noqa: E402

w = MainWindow()
w.resize(1440, 900)
w.show()
app.processEvents()
time.sleep(0.15)
app.processEvents()
w.grab().save(str(SHOTS / "01_shelf.png"))

w.open_document(doc)
# 让写作页截图里能看到预览栏（默认自动模式会隐藏，这里固定显示用于示例）
w.editor._preview_mode = "fixed"
w.editor._apply_rail_visibility()
app.processEvents()
time.sleep(0.3)
app.processEvents()
w.editor._zoom = 1.0
w.grab().save(str(SHOTS / "02_editor.png"))

# 页面预览栏：空页淡化、悬停删除按钮（截取顶部一段，便于排版）
w.editor.rail._hover = 1
app.processEvents()
time.sleep(0.15)
rail_h = min(360, w.editor.rail.height())
rail_pm = w.editor.rail.grab(QRect(0, 0, w.editor.rail.width(), rail_h))
rail_pm.save(str(SHOTS / "rail_page_manage.png"))
w.editor._preview_mode = "auto"
w.editor._peek_shown = False
w.editor._apply_rail_visibility()
w.editor.rail._hover = -1

w.editor._toggle_font_picker()
app.processEvents()
time.sleep(0.15)
app.processEvents()
w.grab().save(str(SHOTS / "09_font_picker.png"))
w.editor.font_picker.hide()

w.editor.set_preview_visible(False, persist=False)
app.processEvents()
time.sleep(0.1)
w.grab().save(str(SHOTS / "10_no_preview.png"))
w.editor.set_preview_visible(True, persist=False)

# 打字动画中途
ed = w.editor
ed._set_caret(len(ed.text), animate=False)
ed.insert_text("新的")
for _ in range(2):
    app.processEvents()
    time.sleep(0.03)
app.processEvents()
w.grab().save(str(SHOTS / "03_writing_mid.png"))

time.sleep(0.5)
app.processEvents()
w.grab().save(str(SHOTS / "04_writing_done.png"))

# 各种纸
for key in ("ruled", "xuan", "grid", "blank", "vintage", "manuscript"):
    doc.paper = key
    ed._paper_anim = None
    ed.update()
    app.processEvents()
    time.sleep(0.05)
    w.grab().save(str(SHOTS / f"paper_{key}.png"))

# 新建卡
w.show_new()
app.processEvents()
time.sleep(0.2)
app.processEvents()
w.grab().save(str(SHOTS / "05_newdoc.png"))

# 小窗口
w.shelf.overlay.hide()
w.stack.setCurrentWidget(w.editor)
w.resize(1024, 700)
app.processEvents()
time.sleep(0.2)
w.grab().save(str(SHOTS / "06_small.png"))

print("saved to", SHOTS)
