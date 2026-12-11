"""全局设置：嵌套默认值 + 点路径读写。"""
from __future__ import annotations

import copy
import json
from pathlib import Path

from .config import data_dir

DEFAULTS: dict = {
    "last_doc": None,
    "preview_visible": True,
    "preview_mode": "auto",         # fixed / auto / hidden
    "view_mode": "scroll",          # scroll / spread / single
    "page_fit": "window",           # window / width
    "page_numbers": {
        "show": True,
        "position": "bottom_center",  # bottom_center / bottom_right
        "format": "number",           # number / fraction / chinese
    },
    "pen": {
        "angle": 38,
        "direction": "right",         # right / left
        "ink": "black",               # black / blue / vermilion / graphite
        "type": "fountain",           # fountain / pencil
    },
    "pen_trajectory": "classic",      # classic / order / off
    "pen_rotate": True,
    "writing_default": "horizontal",  # horizontal / vertical
    "export_dpi": 900,                # 600 / 900 / 1200
    "export_texture": "clean",        # clean / fiber
    "export_border": True,
    "typewriter": False,
    "focus_mode": False,
    "night": False,
    "sound": {
        "enabled": False,
        "kind": "rain",               # rain / pen
        "volume": 0.35,
    },
    "rail_side": "left",              # left / right
    "thumb_size": "medium",           # small / medium / large
    "auto_backup": True,
    "font_default": "wenkai",
    "size_default": "medium",
    "paper_default": "ruled",
    "shelf_view": "grid",             # grid / list
    "shelf_sort": "updated",          # updated / created / title / manual
    "recent_docs": [],
    "ui_scale": 1.0,                  # 界面字号：1.0 / 1.15 / 1.3 / 1.4
}


def _merge(base: dict, override: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


class Settings:
    def __init__(self, path: Path | None = None):
        self.path = Path(path) if path is not None else data_dir() / "settings.json"
        raw: dict = {}
        try:
            if self.path.exists():
                raw = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            raw = {}
        self.data: dict = _merge(DEFAULTS, raw)

    def _walk(self, key: str):
        parts = key.split(".")
        node = self.data
        for p in parts[:-1]:
            if not isinstance(node, dict) or p not in node:
                return None, None
            node = node[p]
        return node, parts[-1]

    def get(self, key: str, default=None):
        node, leaf = self._walk(key)
        if node is None:
            return default
        return node.get(leaf, default)

    def set(self, key: str, value) -> None:
        parts = key.split(".")
        node = self.data
        for p in parts[:-1]:
            if not isinstance(node.get(p), dict):
                node[p] = {}
            node = node[p]
        node[parts[-1]] = value
        self.save()

    def reset(self) -> None:
        keep = self.data.get("last_doc")
        self.data = _merge(DEFAULTS, {})
        if keep:
            self.data["last_doc"] = keep
        self.save()

    def save(self) -> None:
        try:
            self.path.write_text(
                json.dumps(self.data, ensure_ascii=False, indent=1), encoding="utf-8"
            )
        except Exception:
            pass
