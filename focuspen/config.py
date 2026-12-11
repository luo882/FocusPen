"""全局常量与路径。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "专注记"
APP_NAME_EN = "FocusPen"
APP_ID = "FocusPen"
VERSION = "1.4.1"
ORG = "FocusPen"

# 页面尺寸：内部统一使用 96dpi 像素（1 单位 = 1/96 英寸）
MM = 96.0 / 25.4
PAGE_W = 210.0 * MM
PAGE_H = 297.0 * MM
MARGIN_TOP = 20.0 * MM
MARGIN_BOTTOM = 22.0 * MM
MARGIN_LEFT = 22.0 * MM
MARGIN_RIGHT = 18.0 * MM
LINE_SPACING = 1.85

FONT_SIZES = {"small": 14, "medium": 18, "large": 22}
FONT_SIZE_NAMES = {"small": "小", "medium": "中", "large": "大"}
FONT_CHOICES = (
    "wenkai", "brush", "longcang", "zhimang", "liujian", "pen",
    "notoserif", "notosans", "zcool", "inter",
)
FONT_CHOICE_NAMES = {
    "wenkai": "文楷",
    "brush": "毛笔",
    "longcang": "龙藏",
    "zhimang": "志莽行书",
    "liujian": "刘建毛草",
    "pen": "英文手写",
    "notoserif": "思源宋体",
    "notosans": "思源黑体",
    "zcool": "站酷小薇",
    "inter": "英文印刷",
}
FONT_CATEGORY = {
    "wenkai": "hand", "brush": "hand", "longcang": "hand",
    "zhimang": "hand", "liujian": "hand", "pen": "hand",
    "notoserif": "print", "notosans": "print", "zcool": "print", "inter": "print",
}
FONT_SAMPLES = {
    "wenkai": "永字八法", "brush": "永字八法", "longcang": "永字八法",
    "zhimang": "永字八法", "liujian": "永字八法", "pen": "Aa 书写",
    "notoserif": "永字八法", "notosans": "永字八法", "zcool": "永字八法",
    "inter": "Aa Print",
}
PAGE_NUMBER_FORMATS = ("number", "fraction", "chinese")
PAGE_NUMBER_POSITIONS = ("bottom_center", "bottom_right")


def page_number_text(index: int, total: int, fmt: str) -> str:
    if fmt == "fraction":
        return f"{index + 1} / {total}"
    if fmt == "chinese":
        return f"第 {index + 1} 页"
    return str(index + 1)
PAPER_KEYS = ("ruled", "xuan", "grid", "blank", "vintage", "manuscript")
PAPER_NAMES = {
    "ruled": "横线本",
    "xuan": "宣纸",
    "grid": "方格纸",
    "blank": "空白纸",
    "vintage": "复古信纸",
    "manuscript": "中国稿纸",
}
PAGE_CHOICES = (1, 2, 3, 5, 8)

DESK_COLOR = "#D8D3C9"
INK_COLOR = "#1C1C22"

# 断行禁则
NO_LINE_START = "，。、；：？！）》」』】〕…—～·%,.;:?!)]}"
NO_LINE_END = "（《「『【〔([{"


def project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def asset_path(*parts: str) -> Path:
    """兼容 PyInstaller（one-dir 时资源在 _internal/assets）。"""
    base = getattr(sys, "_MEIPASS", None)
    root = Path(base) if base else project_root()
    return root.joinpath("assets", *parts)


def docs_dir() -> Path:
    override = os.environ.get("FOCUSPEN_DOCS")
    if override:
        p = Path(override)
    else:
        try:
            from PySide6.QtCore import QStandardPaths

            loc = QStandardPaths.writableLocation(
                QStandardPaths.StandardLocation.DocumentsLocation
            )
            p = Path(loc) / APP_NAME if loc else Path.home() / "Documents" / APP_NAME
        except Exception:
            p = Path.home() / "Documents" / APP_NAME
    p.mkdir(parents=True, exist_ok=True)
    return p


def data_dir() -> Path:
    override = os.environ.get("FOCUSPEN_DATA")
    if override:
        p = Path(override)
    else:
        base = os.environ.get("APPDATA")
        p = (Path(base) if base else Path.home() / ".focuspen") / APP_NAME
    p.mkdir(parents=True, exist_ok=True)
    return p
