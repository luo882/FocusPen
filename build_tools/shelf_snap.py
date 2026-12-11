"""书架视觉自检：网格、列表、文件夹、回收站。"""
from __future__ import annotations

import os
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "build_tools" / "shots"
SHOTS.mkdir(parents=True, exist_ok=True)
TMP = ROOT / "build_tools" / "_shelf_env"
if TMP.exists():
    shutil.rmtree(TMP)
TMP.mkdir(parents=True, exist_ok=True)
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["FOCUSPEN_DOCS"] = str(TMP / "docs")
os.environ["FOCUSPEN_DATA"] = str(TMP / "data")

sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from focuspen.ui.fonts import BOOK  # noqa: E402
from focuspen.ui.theme import QSS, ui_font  # noqa: E402

BOOK.load()
app.setStyle("Fusion")
app.setFont(ui_font(13))
app.setStyleSheet(QSS)

from focuspen.core import storage  # noqa: E402
from focuspen.core.model import PenDocument  # noqa: E402
from focuspen.ui.main_window import MainWindow  # noqa: E402

samples = [
    ("冬夜手记", "窗外很安静，只剩下风穿过树梢的声音。我坐下来，把纸铺平，让笔尖落在纸上的第一行。", "ruled", "wenkai", ["随笔", "夜"], True),
    ("面套工艺笔记", "座椅面套的缝线走向，决定了坐垫边缘的贴合度。先定基准线，再谈其他。", "grid", "notosans", ["工作", "工艺"], False),
    ("周报 · 第四十九周", "本周完成了三版面套打样，重点检查侧翼包覆与头枕处的松量。", "manuscript", "wenkai", ["工作", "周报"], False),
    ("读《雪国》", "国境の長いトンネルを抜けると雪国であった。", "xuan", "wenkai", ["读书"], False),
    ("给你的一封信", "见字如面。上次说的事，我又想了一遍。", "vintage", "liujian", ["私人"], False),
    ("会议记录", "一、面套新材料打样；二、下周二评审；三、样车排期。", "blank", "zcool", ["工作", "会议"], False),
    ("夏天的雨", "雨落在铁皮棚上，像很多人在远处鼓掌。", "ruled", "zhimang", ["随笔"], False),
    ("英文练习", "The quiet hours are the ones that stay.", "ruled", "pen", ["英语"], False),
]

work = storage.create_folder("工作")
life = storage.create_folder("生活")
for i, (title, text, paper, font, tags, pinned) in enumerate(samples):
    folder = work if "工作" in tags else (life if "私人" in tags else "")
    doc = PenDocument(
        title=title,
        text=text,
        pages=1 + i,
        paper=paper,
        font=font,
        tags=tags,
        pinned=pinned,
        folder=folder,
    )
    storage.save(doc)

trash_doc = PenDocument(title="写坏的一页", text="不要了。", tags=["草稿"])
storage.save(trash_doc)
storage.trash(trash_doc)

w = MainWindow()
w.resize(1440, 900)
w.show()
app.processEvents()
w.shelf.overlay.hide()
w.shelf.set_scope("all")
app.processEvents()
time.sleep(0.2)
app.processEvents()
w.grab().save(str(SHOTS / "shelf_grid.png"))

w.shelf.set_scope("recent")
app.processEvents()
time.sleep(0.1)
w.grab().save(str(SHOTS / "shelf_recent.png"))

w.shelf.set_scope(f"folder:{work}")
app.processEvents()
time.sleep(0.1)
w.grab().save(str(SHOTS / "shelf_folder.png"))

w.shelf.set_scope("all")
w.shelf._toggle_view()
app.processEvents()
time.sleep(0.1)
w.grab().save(str(SHOTS / "shelf_list.png"))
w.shelf._toggle_view()

w.shelf.set_scope("trash")
app.processEvents()
time.sleep(0.1)
w.grab().save(str(SHOTS / "shelf_trash.png"))

w.shelf.set_scope("all")
w.shelf.search.setText("面套")
app.processEvents()
time.sleep(0.1)
w.grab().save(str(SHOTS / "shelf_search.png"))
w.shelf.search.clear()

w.shelf.active_tags = {"工作"}
w.shelf.btn_tag.setText("标签·1")
w.shelf._refresh()
app.processEvents()
time.sleep(0.1)
w.grab().save(str(SHOTS / "shelf_tags.png"))

w.shelf.active_tags.clear()
w.shelf.btn_tag.setText("标签")
w.resize(1024, 720)
w.shelf._refresh()
app.processEvents()
time.sleep(0.1)
w.grab().save(str(SHOTS / "shelf_small.png"))

print("saved to", SHOTS)
