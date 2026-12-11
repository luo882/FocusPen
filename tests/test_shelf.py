import uuid
from pathlib import Path

from PySide6.QtCore import QPoint

from focuspen.config import docs_dir
from focuspen.core import storage
from focuspen.core.model import PenDocument
from focuspen.ui.main_window import MainWindow


def _uid(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


# ----------------------------------------------------------------------
# 存储层：文件夹 / 标签 / 回收站 / 副本 / 导入导出 / 排序
# ----------------------------------------------------------------------
def test_writing_mode_roundtrip(tmp_path):
    doc = PenDocument(title="竖排本", text="一二三", writing_mode="vertical")
    p = storage.save(doc, tmp_path)
    loaded = storage.load(p, tmp_path)
    assert loaded.writing_mode == "vertical"


def test_new_document_uses_writing_default(qapp):
    win = MainWindow()
    win.settings.set("writing_default", "vertical")
    win.create_document("竖排新本", 1, "ruled", "wenkai", "medium")
    assert win.editor.doc.writing_mode == "vertical"
    assert win.editor.layout.vertical is True
    win.settings.set("writing_default", "horizontal")
    win.close()


def test_tags_pinned_order_roundtrip(tmp_path):
    doc = PenDocument(title="元数据", text="x", tags=["工作", "周报"], pinned=True, order=3.5)
    p = storage.save(doc, tmp_path)
    loaded = storage.load(p, tmp_path)
    assert loaded.tags == ["工作", "周报"]
    assert loaded.pinned is True
    assert loaded.order == 3.5


def test_folder_move_and_list(tmp_path):
    doc = PenDocument(title="甲", text="x")
    storage.save(doc, tmp_path)
    folder = storage.create_folder("工作", tmp_path)
    assert folder == "工作"
    storage.move(doc, folder, tmp_path)
    assert doc.folder == "工作"
    assert doc.path.parent == tmp_path / "工作"
    docs = storage.list_documents(tmp_path)
    assert len(docs) == 1
    assert docs[0].folder == "工作"


def test_folder_rename_and_delete(tmp_path):
    storage.create_folder("旧文件夹", tmp_path)
    folder = storage.rename_folder("旧文件夹", "新文件夹", tmp_path)
    assert folder == "新文件夹"
    assert (tmp_path / "新文件夹").is_dir()
    doc = PenDocument(title="乙", text="x")
    doc.folder = folder
    storage.save(doc, tmp_path)
    try:
        storage.delete_folder(folder, tmp_path)
        raised = False
    except OSError:
        raised = True
    assert raised
    storage.move(doc, "", tmp_path)
    storage.delete_folder(folder, tmp_path)
    assert not (tmp_path / "新文件夹").exists()


def test_move_keeps_history(tmp_path):
    doc = PenDocument(title="历史书", text="v1")
    storage.save(doc, tmp_path)
    doc.text = "v2"
    storage.save(doc, tmp_path)
    hist = tmp_path / ".history" / doc.id
    assert hist.is_dir()
    folder = storage.create_folder("资料", tmp_path)
    storage.move(doc, folder, tmp_path)
    doc.text = "v3"
    storage.save(doc, tmp_path)
    assert hist.is_dir()
    assert len(list(hist.glob("*.pen"))) >= 1


def test_old_stem_history_migrates_on_rename(tmp_path):
    doc = PenDocument(title="旧历史", text="v1")
    storage.save(doc, tmp_path)
    old_hist = tmp_path / ".history" / "旧历史"
    old_hist.mkdir(parents=True)
    (old_hist / "20260101-000000.pen").write_text("{}", encoding="utf-8")
    storage.rename(doc, "新历史", tmp_path)
    new_hist = tmp_path / ".history" / doc.id
    assert new_hist.is_dir()
    assert not old_hist.exists()
    assert any(new_hist.glob("*.pen"))


def test_trash_restore_roundtrip(tmp_path):
    folder = storage.create_folder("工作", tmp_path)
    doc = PenDocument(title="待删", text="abc", folder=folder)
    storage.save(doc, tmp_path)
    original = doc.path
    entry = storage.trash(doc, tmp_path)
    assert entry
    assert not original.exists()
    assert doc.path is None
    entries = storage.list_trash(tmp_path)
    assert len(entries) == 1
    assert entries[0]["title"] == "待删"
    restored = storage.restore(entry, tmp_path)
    assert restored is not None and restored.exists()
    assert restored.parent == tmp_path / "工作"
    assert storage.list_trash(tmp_path) == []
    assert len(storage.list_documents(tmp_path)) == 1


def test_trash_purge(tmp_path):
    doc = PenDocument(title="彻底删", text="x")
    storage.save(doc, tmp_path)
    entry = storage.trash(doc, tmp_path)
    storage.purge(entry, tmp_path)
    assert storage.list_trash(tmp_path) == []
    assert storage.list_documents(tmp_path) == []


def test_duplicate_and_import(tmp_path):
    folder = storage.create_folder("工作", tmp_path)
    doc = PenDocument(title="原本", text="x", tags=["a"], folder=folder)
    storage.save(doc, tmp_path)
    clone = storage.duplicate(doc, tmp_path)
    assert clone.id != doc.id
    assert clone.title == "原本 副本"
    assert clone.folder == "工作"
    assert clone.path.exists()

    outside_dir = tmp_path.parent / f"outside-{uuid.uuid4().hex}"
    other = PenDocument(title="外来本", text="外来", tags=["b"])
    storage.save(other, outside_dir)
    imported = storage.import_document(other.path, tmp_path, folder="")
    assert imported.id != other.id
    assert imported.path.parent == tmp_path
    assert imported.tags == ["b"]


def test_export_library(tmp_path):
    storage.save(PenDocument(title="导出甲", text="1"), tmp_path)
    folder = storage.create_folder("资料", tmp_path)
    storage.save(PenDocument(title="导出乙", text="2", folder=folder), tmp_path)
    dest = tmp_path.parent / f"export-{uuid.uuid4().hex}"
    count = storage.export_library(dest, tmp_path)
    assert count == 2
    assert (dest / "专注记-导出清单.json").exists()
    assert (dest / "资料" / "导出乙.pen").exists()


def test_sort_documents_pinned_and_manual(tmp_path):
    a = PenDocument(title="B本", text="", order=2)
    b = PenDocument(title="A本", text="", order=1)
    c = PenDocument(title="顶本", text="", order=9, pinned=True)
    docs = storage.sort_documents([a, b, c], "manual")
    assert docs[0] is c
    assert [d.title for d in docs[1:]] == ["A本", "B本"]
    by_title = storage.sort_documents([a, b], "title")
    assert [d.title for d in by_title] == ["A本", "B本"]


# ----------------------------------------------------------------------
# 书架界面
# ----------------------------------------------------------------------
def test_shelf_search_and_scope(qapp):
    tag = _uid("搜索")
    doc = PenDocument(title=f"书目{tag}", text=f"内容{tag}", tags=[tag])
    storage.save(doc)
    win = MainWindow()
    win.shelf.reload()
    win.shelf.search.setText(tag)
    assert [it.key for it in win.shelf.grid.items] == [doc.id]
    win.shelf.search.clear()

    folder = storage.create_folder(_uid("文件夹"))
    storage.move(doc, folder)
    win.shelf.reload()
    win.shelf.set_scope(f"folder:{folder}")
    assert doc.id in [it.key for it in win.shelf.grid.items]
    win.close()


def test_ui_scale_changes_interface_only(qapp):
    from focuspen.ui import theme

    win = MainWindow()
    doc = PenDocument(title=f"字号{_uid('本')}", text="文稿的字不能跟着变。")
    storage.save(doc)
    win.open_path(doc.path)
    text_px = win.editor.font.pixelSize()
    combo = win.settings_overlay.cb_ui
    combo.setCurrentIndex(combo.findData("1.4"))
    qapp.processEvents()
    assert float(win.settings.get("ui_scale")) == 1.4
    assert theme.ui_scale() == 1.4
    assert win.shelf.search.height() == theme.pxs(32)
    assert win.settings_overlay._row_labels[0].minimumWidth() == theme.pxs(96)
    assert theme.ui_font(12).pixelSize() == round(12 * 1.4)
    assert win.editor.font.pixelSize() == text_px

    combo.setCurrentIndex(combo.findData("1.0"))
    qapp.processEvents()
    assert theme.ui_scale() == 1.0
    assert win.shelf.search.height() == 32
    win.close()


def test_shelf_view_toggle_persists(qapp):
    win = MainWindow()
    win.shelf.view_mode = "grid"
    win.shelf._toggle_view()
    assert win.settings.get("shelf_view") == "list"
    assert win.shelf.grid.view_mode == "list"
    win.shelf._toggle_view()
    assert win.settings.get("shelf_view") == "grid"
    win.close()


def test_shelf_trash_scope_and_restore(qapp):
    doc = PenDocument(title=f"回收{_uid('本')}", text="x")
    storage.save(doc)
    win = MainWindow()
    win.shelf.reload()
    win.shelf.note_recent(doc.path)
    entry = storage.trash(doc)
    assert entry
    win.shelf.set_scope("trash")
    assert entry in [it.key for it in win.shelf.grid.items]
    win.shelf._restore_trash([entry])
    assert storage.list_trash() == []
    win.shelf.set_scope("all")
    win.close()


def test_shelf_manual_reorder(qapp):
    folder = storage.create_folder(_uid("排序"))
    d1 = PenDocument(title=f"一{_uid('x')}", text="", folder=folder)
    d2 = PenDocument(title=f"二{_uid('x')}", text="", folder=folder)
    storage.save(d1)
    storage.save(d2)
    win = MainWindow()
    win.shelf.sort_key = "manual"
    win.shelf.set_scope(f"folder:{folder}")
    keys = [it.key for it in win.shelf.grid.items]
    assert d2.id in keys and d1.id in keys
    before = d2.updated
    win.shelf._reorder([d2.id], 0)
    win.shelf.reload()
    win.shelf.set_scope(f"folder:{folder}")
    order = [it.key for it in win.shelf.grid.items]
    assert order[0] == d2.id
    moved = next(d for d in storage.list_documents() if d.id == d2.id)
    assert moved.updated == before
    win.close()


def test_shelf_drag_to_folder(qapp):
    folder = storage.create_folder(_uid("拖拽"))
    doc = PenDocument(title=f"拖拽{_uid('本')}", text="x")
    storage.save(doc)
    win = MainWindow()
    win.resize(1280, 860)
    win.show()
    win.shelf.reload()
    app = qapp
    app.processEvents()
    rail = win.shelf.rail
    row = next(r for r in rail._rows if r.kind == "folder" and r.label == folder)
    point = QPoint(rail.width() // 2, int(row.y - rail._scroll + 16))
    global_pos = rail.mapToGlobal(point)
    assert rail.drop_target(global_pos) == folder
    win.shelf._on_drag_released(global_pos, [doc.id], -1)
    app.processEvents()
    moved = next(d for d in storage.list_documents() if d.id == doc.id)
    assert moved.folder == folder

    win.shelf.reload()
    win.shelf.set_scope(f"folder:{folder}")
    row = next(r for r in rail._rows if r.kind == "unfiled")
    global_pos = rail.mapToGlobal(QPoint(rail.width() // 2, int(row.y - rail._scroll + 16)))
    assert rail.drop_target(global_pos) == ""
    win.shelf._on_drag_released(global_pos, [doc.id], -1)
    app.processEvents()
    moved = next(d for d in storage.list_documents() if d.id == doc.id)
    assert moved.folder == ""
    win.close()


def test_shelf_recent(qapp):
    doc = PenDocument(title=f"最近{_uid('本')}", text="x")
    other = PenDocument(title=f"更近{_uid('本')}", text="y")
    storage.save(doc)
    storage.save(other)
    win = MainWindow()
    win.shelf.reload()
    win.shelf.note_recent(doc.path)
    win.shelf.note_recent(other.path)
    recent = win.shelf._recent_docs()
    assert [d.id for d in recent[:2]] == [other.id, doc.id]
    win.close()


def test_back_to_shelf_prevents_stale_write(qapp):
    folder_a = storage.create_folder(_uid("旧夹"))
    folder_b = storage.create_folder(_uid("新夹"))
    doc = PenDocument(title=f"迁移{_uid('本')}", text="正文", folder=folder_a)
    storage.save(doc)
    old_path = doc.path
    win = MainWindow()
    win.open_path(old_path)
    assert win.editor.doc is not None
    win.back_to_shelf()
    assert win.editor.doc is None

    fresh = storage.load(old_path)
    storage.move(fresh, folder_b)
    win.close()
    assert not old_path.exists()
    matches = [d for d in storage.list_documents() if d.id == doc.id]
    assert len(matches) == 1
    assert matches[0].folder == folder_b


def test_folder_rename_rewrites_recent_paths(qapp):
    old = storage.create_folder(_uid("旧名"))
    doc = PenDocument(title=f"夹内{_uid('本')}", text="x", folder=old)
    storage.save(doc)
    win = MainWindow()
    win.shelf.note_recent(doc.path)
    win.settings.set("last_doc", str(doc.path))
    new = storage.rename_folder(old, _uid("新名"))
    win.shelf._rewrite_paths_for_folder(old, new)
    recent = win.settings.get("recent_docs", [])
    assert str(docs_dir() / new / doc.path.name) in recent
    assert win.settings.get("last_doc") == str(docs_dir() / new / doc.path.name)
    win.close()


def test_drop_highlight_paints(qapp):
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtGui import QPainter, QPixmap

    from focuspen.ui.folder_rail import FolderRail
    from focuspen.ui.shelf_grid import NotebookGrid, ShelfItem

    rail = FolderRail()
    rail.resize(220, 420)
    rail.set_state("all", [("工作", 1)], {"all": 1, "unfiled": 1}, 0, 0)
    rail.set_drop_target("工作")
    row = next(r for r in rail._rows if r.kind == "folder")
    pm = QPixmap(220, 420)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    rail._paint_row(p, row, QRectF(2, row.y, 216, 30))
    p.end()

    grid = NotebookGrid()
    grid.resize(420, 320)
    grid.set_items(
        [
            ShelfItem(key="a", title="甲", pages=1),
            ShelfItem(key="b", title="乙", pages=1),
        ]
    )
    grid.manual_mode = True
    grid._drop_index = 0
    pm2 = QPixmap(420, 320)
    pm2.fill(Qt.GlobalColor.transparent)
    p2 = QPainter(pm2)
    grid._paint_drop_line(p2, grid._rects())
    p2.end()


def test_shelf_menus_build(qapp):
    folder = storage.create_folder(_uid("菜单"))
    doc = PenDocument(title=f"菜单{_uid('本')}", text="x", tags=["t"], folder=folder)
    other = PenDocument(title=f"菜单二{_uid('本')}", text="y", tags=["u"])
    storage.save(doc)
    storage.save(other)
    win = MainWindow()
    win.shelf.reload()
    single = win.shelf._build_docs_menu([doc])
    assert {a.text() for a in single.actions() if a.text()} >= {"打开", "重命名…", "编辑标签…", "另存副本"}
    batch = win.shelf._build_docs_menu([doc, other])
    assert any("批量删除" in a.text() for a in batch.actions())
    folder_menu = win.shelf._build_folder_menu(folder)
    assert {a.text() for a in folder_menu.actions()} >= {"重命名文件夹…", "删除文件夹"}
    entry = storage.trash(other)
    trash_menu = win.shelf._build_trash_menu([entry])
    assert any(a.text() == "恢复" for a in trash_menu.actions())
    storage.restore(entry)
    win.close()


def test_create_document_in_folder(qapp):
    folder = storage.create_folder(_uid("新建于"))
    win = MainWindow()
    win.create_document("夹里的新本", 1, "ruled", "wenkai", "medium", folder)
    assert win.editor.doc.folder == folder
    assert win.editor.doc.path.parent == docs_dir() / folder
    assert win.editor.doc.path.exists()
    win.close()
