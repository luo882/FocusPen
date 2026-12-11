"""性能测量，输出 JSON 供评测报告使用。"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication  # noqa: E402

t0 = time.perf_counter()
app = QApplication([])
from focuspen.ui.fonts import BOOK  # noqa: E402
from focuspen.ui.theme import QSS  # noqa: E402

BOOK.load()
app.setStyle("Fusion")
app.setStyleSheet(QSS)
boot = time.perf_counter() - t0

from focuspen.core.layout import LayoutEngine  # noqa: E402
from focuspen.core.model import PenDocument  # noqa: E402
from focuspen.core.export import export_document  # noqa: E402
from focuspen.ui.editor import EditorWidget  # noqa: E402

engine = LayoutEngine(BOOK.make_font("wenkai", 24), 24)
text = ("专注写作是一件安静的事。\n" * 140)  # ~1960 字
times = []
for _ in range(5):
    s = time.perf_counter()
    layout = engine.build(text, 8)
    times.append(time.perf_counter() - s)

doc = PenDocument(title="性能", text=text, pages=8)
s = time.perf_counter()
export_document(doc, ROOT / "build_tools" / "_perf.pdf")
pdf_time = time.perf_counter() - s

ed = EditorWidget()
ed.resize(1440, 900)
ed.show()
s = time.perf_counter()
ed.load_document(doc)
first = time.perf_counter() - s
s = time.perf_counter()
pm = ed.grab()
paint = time.perf_counter() - s

data = {
    "boot_fonts_s": round(boot, 3),
    "layout_1960_chars_ms_avg": round(sum(times) / len(times) * 1000, 2),
    "layout_1960_chars_ms_max": round(max(times) * 1000, 2),
    "pages_for_1960_chars": len(layout.pages),
    "pdf_export_8_pages_s": round(pdf_time, 3),
    "editor_load_s": round(first, 3),
    "editor_paint_s": round(paint, 3),
    "grab_px": [pm.width(), pm.height()],
}
(ROOT / "build_tools" / "perf.json").write_text(
    json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8"
)
print(json.dumps(data, ensure_ascii=False, indent=1))
