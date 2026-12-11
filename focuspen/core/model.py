"""文档模型。"""
from __future__ import annotations

import dataclasses
import datetime as _dt
import uuid
from pathlib import Path


def now_iso() -> str:
    return _dt.datetime.now().replace(microsecond=0).isoformat()


@dataclasses.dataclass
class PenDocument:
    id: str = dataclasses.field(default_factory=lambda: uuid.uuid4().hex)
    title: str = "未命名"
    text: str = ""
    pages: int = 1
    paper: str = "ruled"
    font: str = "wenkai"
    font_size: str = "medium"
    writing_mode: str = "horizontal"   # horizontal / vertical
    created: str = dataclasses.field(default_factory=now_iso)
    updated: str = dataclasses.field(default_factory=now_iso)
    tags: list[str] = dataclasses.field(default_factory=list)
    pinned: bool = False
    order: float = 0.0
    path: Path | None = dataclasses.field(default=None, repr=False, compare=False)
    # 运行时字段：相对“文档\专注记”的文件夹名，空串表示未分类。不写入文件。
    folder: str = dataclasses.field(default="", repr=False, compare=False)

    # ---------- 序列化 ----------
    def to_dict(self) -> dict:
        return {
            "format": "focuspen",
            "version": 1,
            "id": self.id,
            "title": self.title,
            "text": self.text,
            "pages": self.pages,
            "paper": self.paper,
            "font": self.font,
            "font_size": self.font_size,
            "writing_mode": self.writing_mode,
            "created": self.created,
            "updated": self.updated,
            "tags": list(self.tags),
            "pinned": bool(self.pinned),
            "order": float(self.order or 0.0),
        }

    @classmethod
    def from_dict(cls, data: dict, path: Path | None = None) -> "PenDocument":
        raw_tags = data.get("tags") or []
        tags: list[str] = []
        if isinstance(raw_tags, list):
            for tag in raw_tags:
                text = str(tag).strip()
                if text and text not in tags:
                    tags.append(text[:24])
        return cls(
            id=str(data.get("id") or uuid.uuid4().hex),
            title=str(data.get("title") or "未命名"),
            text=str(data.get("text") or ""),
            pages=int(data.get("pages") or 1),
            paper=str(data.get("paper") or "ruled"),
            font=str(data.get("font") or "wenkai"),
            font_size=str(data.get("font_size") or "medium"),
            writing_mode=str(data.get("writing_mode") or "horizontal"),
            created=str(data.get("created") or now_iso()),
            updated=str(data.get("updated") or now_iso()),
            tags=tags,
            pinned=bool(data.get("pinned") or False),
            order=float(data.get("order") or 0.0),
            path=path,
        )

    def touch(self) -> None:
        self.updated = now_iso()

    def clone(self) -> "PenDocument":
        return dataclasses.replace(
            self, path=self.path, folder=self.folder, tags=list(self.tags)
        )

    @property
    def display_pages(self) -> int:
        return self.pages

    @property
    def snippet(self) -> str:
        """正文前两行非空文字，用于书架封面预览。"""
        lines = [line.strip() for line in (self.text or "").splitlines() if line.strip()]
        return " ".join(lines[:2])[:120]
