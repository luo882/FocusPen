"""文档存取：原子写入、自动改名、书架扫描、文件夹、回收站与导出。"""
from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
import time
import uuid
from pathlib import Path

from ..config import docs_dir
from .model import PenDocument, now_iso

_ILLEGAL = re.compile(r'[\\/:*?"<>|\r\n\t]')
TRASH_DIR = ".trash"
HISTORY_DIR = ".history"


# ----------------------------------------------------------------------
def _base(base_dir: Path | None = None) -> Path:
    return Path(base_dir) if base_dir else docs_dir()


def safe_filename(title: str, fallback: str = "未命名") -> str:
    name = _ILLEGAL.sub("", (title or "").strip())
    name = name.strip(" .")
    name = re.sub(r"\s+", " ", name)
    if not name:
        name = fallback
    return name[:48]


def safe_folder(name: str, fallback: str = "新建文件夹") -> str:
    cleaned = _ILLEGAL.sub("", (name or "").strip()).strip(" .")
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned or cleaned in (".", ".."):
        cleaned = fallback
    return cleaned[:40]


def _clean_folder(folder: str | None) -> str:
    if not folder:
        return ""
    parts = []
    for part in str(folder).replace("\\", "/").split("/"):
        if part.strip() in ("", ".", ".."):
            continue
        parts.append(safe_folder(part))
    return "/".join(parts)


def _rel_folder(path: Path, base: Path) -> str:
    try:
        rel = Path(path).parent.relative_to(base)
    except ValueError:
        return ""
    parts = [p for p in rel.parts if p and not p.startswith(".")]
    return "/".join(parts)


def _unique_path(base_dir: Path, stem: str, keep: Path | None = None) -> Path:
    candidate = base_dir / f"{stem}.pen"
    n = 2
    while candidate.exists() and (keep is None or candidate.resolve() != keep.resolve()):
        candidate = base_dir / f"{stem} ({n}).pen"
        n += 1
    return candidate


# ----------------------------------------------------------------------
def _history_dir(base: Path, doc: PenDocument) -> Path:
    return base / HISTORY_DIR / doc.id


def _migrate_history(base: Path, doc: PenDocument, title: str | None = None) -> None:
    """旧版本按书名存历史，改为按 id 存，避免同名撞车。"""
    old = base / HISTORY_DIR / safe_filename(title or doc.title)
    new = _history_dir(base, doc)
    if old.is_dir() and old.resolve() != new.resolve() and not new.exists():
        try:
            old.rename(new)
        except OSError:
            pass


def _history_backup(src: Path, base: Path, doc: PenDocument) -> None:
    if not src.exists():
        return
    _migrate_history(base, doc)
    hist = _history_dir(base, doc)
    hist.mkdir(parents=True, exist_ok=True)
    files = sorted(hist.glob("*.pen"), key=lambda p: p.stat().st_mtime)
    if files and (time.time() - files[-1].stat().st_mtime) < 3600:
        return
    stamp = time.strftime("%Y%m%d-%H%M%S")
    dst = hist / f"{stamp}.pen"
    n = 1
    while dst.exists():
        dst = hist / f"{stamp}-{n}.pen"
        n += 1
    try:
        shutil.copy2(src, dst)
    except OSError:
        return
    files = sorted(hist.glob("*.pen"), key=lambda p: p.stat().st_mtime)
    for old_file in files[:-40]:
        try:
            old_file.unlink()
        except OSError:
            pass


def save(
    doc: PenDocument,
    base_dir: Path | None = None,
    backup: bool = True,
    touch: bool = True,
) -> Path:
    base = _base(base_dir)
    base.mkdir(parents=True, exist_ok=True)
    stem = safe_filename(doc.title)
    if touch:
        doc.touch()

    old = Path(doc.path) if doc.path else None
    if old is not None:
        old.parent.mkdir(parents=True, exist_ok=True)
        folder = _rel_folder(old, base)
        target = old if old.stem == stem else _unique_path(old.parent, stem, keep=old)
    else:
        folder = _clean_folder(doc.folder)
        target_dir = base / folder if folder else base
        target_dir.mkdir(parents=True, exist_ok=True)
        target = _unique_path(target_dir, stem)

    payload = json.dumps(doc.to_dict(), ensure_ascii=False, indent=1)

    if target.exists():
        try:
            shutil.copy2(target, target.with_suffix(".pen.bak"))
        except OSError:
            pass
        if backup:
            _history_backup(target, base, doc)
    elif backup and old is not None and old.exists():
        _history_backup(old, base, doc)

    fd, tmp = tempfile.mkstemp(prefix=".tmp-", suffix=".pen", dir=str(target.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(payload)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, target)
    finally:
        if os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except OSError:
                pass

    if old is not None and old.resolve() != target.resolve() and old.exists():
        old_bak = old.with_suffix(".pen.bak")
        new_bak = target.with_suffix(".pen.bak")
        if old_bak.exists():
            try:
                if new_bak.exists():
                    new_bak.unlink()
                old_bak.replace(new_bak)
            except OSError:
                pass
        try:
            old.unlink()
        except OSError:
            pass

    doc.path = target
    doc.folder = _rel_folder(target, base)
    return target


def load(path: Path | str, base_dir: Path | None = None) -> PenDocument:
    p = Path(path)
    data = json.loads(p.read_text(encoding="utf-8"))
    doc = PenDocument.from_dict(data, path=p)
    doc.folder = _rel_folder(p, _base(base_dir))
    return doc


def list_documents(base_dir: Path | None = None) -> list[PenDocument]:
    base = _base(base_dir)
    docs: list[PenDocument] = []
    if not base.exists():
        return docs
    for p in base.rglob("*.pen"):
        try:
            rel = p.relative_to(base)
        except ValueError:
            continue
        if any(part.startswith(".") for part in rel.parts):
            continue
        if p.name.startswith(".tmp-"):
            continue
        try:
            docs.append(load(p, base))
        except Exception:
            continue
    docs.sort(key=lambda d: d.updated, reverse=True)
    return docs


def delete(doc: PenDocument, base_dir: Path | None = None) -> None:
    """永久删除（保留给旧调用与测试；界面统一走 trash）。"""
    if doc.path:
        p = Path(doc.path)
    else:
        p = (_base(base_dir) / _clean_folder(doc.folder)) / f"{safe_filename(doc.title)}.pen"
    for f in (p, p.with_suffix(".pen.bak")):
        try:
            if f.exists():
                f.unlink()
        except OSError:
            pass


def new_document(
    title: str,
    pages: int,
    paper: str,
    font: str,
    font_size: str,
    folder: str = "",
    writing_mode: str = "horizontal",
) -> PenDocument:
    return PenDocument(
        title=title,
        pages=max(1, int(pages)),
        paper=paper,
        font=font,
        font_size=font_size,
        writing_mode=writing_mode if writing_mode in ("horizontal", "vertical") else "horizontal",
        text="",
        created=now_iso(),
        updated=now_iso(),
        folder=_clean_folder(folder),
    )


# ----------------------------------------------------------------------
# 文件夹
# ----------------------------------------------------------------------
def list_folders(base_dir: Path | None = None) -> list[str]:
    base = _base(base_dir)
    if not base.exists():
        return []
    return sorted(
        p.name
        for p in base.iterdir()
        if p.is_dir() and not p.name.startswith(".") and p.name not in (TRASH_DIR, HISTORY_DIR)
    )


def create_folder(name: str, base_dir: Path | None = None) -> str:
    base = _base(base_dir)
    folder = safe_folder(name)
    target = base / folder
    if target.exists():
        raise FileExistsError("同名文件夹已存在")
    target.mkdir(parents=True, exist_ok=True)
    return folder


def rename_folder(old: str, new: str, base_dir: Path | None = None) -> str:
    base = _base(base_dir)
    old_path = base / _clean_folder(old)
    folder = safe_folder(new)
    new_path = base / folder
    if old_path.resolve() == new_path.resolve():
        return old_path.name
    if not old_path.is_dir():
        raise FileNotFoundError("文件夹不存在")
    if new_path.exists():
        raise FileExistsError("同名文件夹已存在")
    old_path.rename(new_path)
    return folder


def delete_folder(name: str, base_dir: Path | None = None) -> None:
    base = _base(base_dir)
    target = base / _clean_folder(name)
    if not target.is_dir():
        return
    if any(child for child in target.iterdir()):
        raise OSError("文件夹不为空")
    target.rmdir()


def move(doc: PenDocument, folder: str, base_dir: Path | None = None) -> Path:
    """把一个本子移到另一个文件夹。文件夹为空串表示未分类。"""
    base = _base(base_dir)
    folder = _clean_folder(folder)
    if doc.path is None:
        doc.folder = folder
        return save(doc, base)
    src = Path(doc.path)
    _migrate_history(base, doc)
    dest_dir = base / folder if folder else base
    dest_dir.mkdir(parents=True, exist_ok=True)
    if src.parent.resolve() == dest_dir.resolve():
        doc.folder = folder
        return src
    target = _unique_path(dest_dir, src.stem)
    shutil.move(str(src), str(target))
    old_bak = src.with_suffix(".pen.bak")
    if old_bak.exists():
        new_bak = target.with_suffix(".pen.bak")
        try:
            if new_bak.exists():
                new_bak.unlink()
            shutil.move(str(old_bak), str(new_bak))
        except OSError:
            pass
    doc.path = target
    doc.folder = _rel_folder(target, base)
    return target


def rename(doc: PenDocument, title: str, base_dir: Path | None = None) -> Path:
    base = _base(base_dir)
    _migrate_history(base, doc, doc.title)
    doc.title = (title or "").strip() or "未命名"
    return save(doc, base)


# ----------------------------------------------------------------------
# 副本 / 导入 / 导出
# ----------------------------------------------------------------------
def duplicate(doc: PenDocument, base_dir: Path | None = None) -> PenDocument:
    clone = doc.clone()
    clone.id = uuid.uuid4().hex
    clone.title = f"{doc.title} 副本"
    clone.created = now_iso()
    clone.updated = now_iso()
    clone.pinned = False
    clone.order = 0.0
    clone.path = None
    save(clone, base_dir)
    return clone


def import_document(path: Path | str, base_dir: Path | None = None, folder: str = "") -> PenDocument:
    src = Path(path)
    doc = load(src, base_dir)
    doc.id = uuid.uuid4().hex
    doc.path = None
    doc.folder = _clean_folder(folder)
    doc.updated = now_iso()
    save(doc, base_dir)
    return doc


def export_library(dest: Path | str, base_dir: Path | None = None) -> int:
    base = _base(base_dir)
    out = Path(dest)
    out.mkdir(parents=True, exist_ok=True)
    docs = list_documents(base)
    manifest = []
    for doc in docs:
        if doc.path is None:
            continue
        target_dir = out / doc.folder if doc.folder else out
        target_dir.mkdir(parents=True, exist_ok=True)
        target = _unique_path(target_dir, safe_filename(doc.title))
        shutil.copy2(doc.path, target)
        manifest.append(
            {
                "title": doc.title,
                "folder": doc.folder,
                "pages": doc.pages,
                "tags": list(doc.tags),
                "pinned": bool(doc.pinned),
                "created": doc.created,
                "updated": doc.updated,
                "file": target.relative_to(out).as_posix(),
                "id": doc.id,
            }
        )
    (out / "专注记-导出清单.json").write_text(
        json.dumps(
            {"format": "focuspen-library", "version": 1, "exported": now_iso(), "docs": manifest},
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )
    return len(manifest)


# ----------------------------------------------------------------------
# 回收站
# ----------------------------------------------------------------------
def _trash_root(base: Path) -> Path:
    return base / TRASH_DIR


def _entry_meta(entry: Path) -> dict:
    meta_path = entry / "meta.json"
    try:
        data = json.loads(meta_path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    return {}


def trash(doc: PenDocument, base_dir: Path | None = None) -> str:
    """把本子移进软件内回收站，可恢复。返回回收站条目标识。"""
    base = _base(base_dir)
    if doc.path is None:
        return ""
    src = Path(doc.path)
    if not src.exists():
        return ""
    _migrate_history(base, doc)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    entry_id = f"{stamp}-{uuid.uuid4().hex[:6]}"
    entry = _trash_root(base) / entry_id
    entry.mkdir(parents=True, exist_ok=True)
    try:
        original = src.relative_to(base).as_posix()
    except ValueError:
        original = src.name
    try:
        shutil.move(str(src), str(entry / src.name))
    except OSError:
        return ""
    bak = src.with_suffix(".pen.bak")
    if bak.exists():
        try:
            shutil.move(str(bak), str(entry / bak.name))
        except OSError:
            pass
    hist = base / HISTORY_DIR / doc.id
    if hist.exists():
        try:
            shutil.move(str(hist), str(entry / "history"))
        except OSError:
            pass
    meta = {
        "id": doc.id,
        "title": doc.title,
        "original": original,
        "deleted": now_iso(),
        "pages": doc.pages,
        "tags": list(doc.tags),
    }
    (entry / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    doc.path = None
    return entry_id


def list_trash(base_dir: Path | None = None) -> list[dict]:
    base = _base(base_dir)
    root = _trash_root(base)
    entries: list[dict] = []
    if not root.exists():
        return entries
    for entry in sorted(root.iterdir(), reverse=True):
        if not entry.is_dir():
            continue
        meta = _entry_meta(entry)
        pen = next(iter(entry.glob("*.pen")), None)
        title = str(meta.get("title") or (pen.stem if pen else "未命名"))
        entries.append(
            {
                "entry": entry.name,
                "title": title,
                "deleted": str(meta.get("deleted") or ""),
                "original": str(meta.get("original") or ""),
                "pages": int(meta.get("pages") or 1),
                "tags": list(meta.get("tags") or []),
                "_path": entry,
                "_pen": pen,
            }
        )
    entries.sort(key=lambda e: e["deleted"], reverse=True)
    return entries


def _trash_entry(entry_id: str, base: Path) -> Path | None:
    entry = _trash_root(base) / Path(entry_id).name
    return entry if entry.is_dir() else None


def restore(entry_id: str, base_dir: Path | None = None) -> Path | None:
    base = _base(base_dir)
    entry = _trash_entry(entry_id, base)
    if entry is None:
        return None
    meta = _entry_meta(entry)
    pen = next(iter(entry.glob("*.pen")), None)
    if pen is None:
        return None
    original = Path(str(meta.get("original") or pen.name))
    if original.is_absolute() or ".." in original.parts:
        original = Path(pen.name)
    dest_dir = base / original.parent
    dest_dir.mkdir(parents=True, exist_ok=True)
    target = _unique_path(dest_dir, pen.stem if pen.stem else safe_filename(meta.get("title") or "未命名"))
    try:
        shutil.move(str(pen), str(target))
    except OSError:
        return None
    bak = entry / f"{pen.name}.bak"
    if bak.exists():
        try:
            shutil.move(str(bak), str(target.with_suffix(".pen.bak")))
        except OSError:
            pass
    hist = entry / "history"
    if hist.is_dir():
        dest_hist = base / HISTORY_DIR / str(meta.get("id") or uuid.uuid4().hex)
        if not dest_hist.exists():
            try:
                shutil.move(str(hist), str(dest_hist))
            except OSError:
                pass
        else:
            dest_hist.mkdir(parents=True, exist_ok=True)
            for f in hist.glob("*.pen"):
                dst = dest_hist / f.name
                if dst.exists():
                    dst = dest_hist / f"{f.stem}-restored{f.suffix}"
                try:
                    shutil.move(str(f), str(dst))
                except OSError:
                    pass
            shutil.rmtree(hist, ignore_errors=True)
    try:
        shutil.rmtree(entry, ignore_errors=True)
    except OSError:
        pass
    return target


def purge(entry_id: str, base_dir: Path | None = None) -> None:
    base = _base(base_dir)
    entry = _trash_entry(entry_id, base)
    if entry is not None:
        shutil.rmtree(entry, ignore_errors=True)


def empty_trash(base_dir: Path | None = None) -> int:
    base = _base(base_dir)
    entries = list_trash(base)
    for e in entries:
        purge(e["entry"], base)
    return len(entries)


def purge_old(days: int = 30, base_dir: Path | None = None) -> int:
    """清理超过保留期的回收站条目。"""
    import datetime as _dt

    base = _base(base_dir)
    cutoff = _dt.datetime.now() - _dt.timedelta(days=max(1, days))
    removed = 0
    for e in list_trash(base):
        try:
            deleted = _dt.datetime.fromisoformat(e["deleted"])
        except Exception:
            deleted = None
        if deleted is None:
            try:
                deleted = _dt.datetime.fromtimestamp(e["_path"].stat().st_mtime)
            except OSError:
                continue
        if deleted < cutoff:
            purge(e["entry"], base)
            removed += 1
    return removed


# ----------------------------------------------------------------------
def sort_documents(docs: list[PenDocument], key: str = "updated") -> list[PenDocument]:
    pinned = [d for d in docs if d.pinned]
    rest = [d for d in docs if not d.pinned]

    if key == "title":
        pinned.sort(key=lambda d: (d.title or ""))
        rest.sort(key=lambda d: (d.title or ""))
    elif key == "created":
        pinned.sort(key=lambda d: d.created, reverse=True)
        rest.sort(key=lambda d: d.created, reverse=True)
    elif key == "manual":
        pinned.sort(key=lambda d: (d.order or 0.0, d.updated), reverse=False)
        rest.sort(key=lambda d: (d.order or 0.0, d.updated))
        # 未编号的本子（order=0）放在最后
        pinned.sort(key=lambda d: (0 if d.order else 1, d.order or 0.0))
        rest.sort(key=lambda d: (0 if d.order else 1, d.order or 0.0))
    else:
        pinned.sort(key=lambda d: d.updated, reverse=True)
        rest.sort(key=lambda d: d.updated, reverse=True)
    return pinned + rest
