"""颜色、字号与 QSS。"""
from __future__ import annotations

from PySide6.QtGui import QFont

INK = "#1C1C22"
INK_SOFT = "#3F3F46"
MUTED = "#8B857A"
DESK = "#D8D3C9"
DESK_DARK = "#CFC9BD"
PAPER_EDGE = "#C9C2B4"
ACCENT = "#8A6544"

UI_FAMILY = "Microsoft YaHei UI"
UI_FALLBACKS = [UI_FAMILY, "Microsoft YaHei", "SimSun", "LXGW WenKai"]

# 界面缩放：只作用于按钮、设置、书架等界面文字，不作用于文稿字体。
UI_SCALE = 1.0


def set_ui_scale(value) -> None:
    global UI_SCALE
    try:
        scale = float(value)
    except (TypeError, ValueError):
        scale = 1.0
    UI_SCALE = max(0.9, min(1.4, scale))


def ui_scale() -> float:
    return UI_SCALE


def pxs(value: float) -> int:
    return max(1, int(round(float(value) * UI_SCALE)))


def ui_font(px: int, weight: QFont.Weight | None = None) -> QFont:
    f = QFont()
    f.setFamilies(UI_FALLBACKS)
    f.setPixelSize(max(9, int(round(px * UI_SCALE))))
    if weight is not None:
        f.setWeight(weight)
    return f


def build_qss() -> str:
    return f"""
* {{
    font-family: "{UI_FAMILY}", "Microsoft YaHei", "SimSun", "LXGW WenKai";
    color: {INK_SOFT};
}}
QLineEdit {{
    background: transparent;
    border: none;
    border-bottom: 1px solid rgba(60,60,60,0.25);
    padding: {pxs(3)}px {pxs(2)}px;
    font-size: {pxs(15)}px;
    color: {INK};
    selection-background-color: #D9CFC0;
}}
QLineEdit:focus {{
    border-bottom: 1px solid rgba(60,60,60,0.55);
}}
QToolButton {{
    background: transparent;
    border: none;
    border-radius: {pxs(5)}px;
    padding: {pxs(3)}px;
}}
QToolButton:hover {{
    background: rgba(0,0,0,0.06);
}}
QToolButton:pressed {{
    background: rgba(0,0,0,0.10);
}}
QToolButton:disabled {{
    color: rgba(80,76,68,120);
}}
QPushButton {{
    background: transparent;
    border: 1px solid rgba(60,60,60,0.18);
    border-radius: {pxs(6)}px;
    padding: {pxs(6)}px {pxs(14)}px;
    font-size: {pxs(13)}px;
    color: {INK_SOFT};
}}
QPushButton:hover {{
    background: rgba(0,0,0,0.045);
}}
QPushButton:checked {{
    background: rgba(80,60,40,0.10);
    border: 1px solid rgba(80,60,40,0.45);
    color: {INK};
}}
QPushButton#primary {{
    background: #2B2B30;
    color: #F7F4EC;
    border: none;
    padding: {pxs(9)}px {pxs(26)}px;
    border-radius: {pxs(7)}px;
    font-size: {pxs(14)}px;
}}
QPushButton#primary:hover {{
    background: #3A3A41;
}}
QPushButton:disabled {{
    color: rgba(80,76,68,120);
    border-color: rgba(60,60,60,0.10);
}}
QSpinBox {{
    background: transparent;
    border: 1px solid rgba(60,60,60,0.18);
    border-radius: {pxs(5)}px;
    padding: {pxs(3)}px {pxs(6)}px;
    min-width: {pxs(48)}px;
}}
"""


QSS = build_qss()
