from focuspen.core import storage
from focuspen.core.model import PenDocument


def test_save_load_roundtrip(tmp_path):
    doc = PenDocument(title="测试/书名", text="你好\n世界", pages=3, paper="xuan")
    p = storage.save(doc, tmp_path)
    assert p.exists()
    assert p.name == "测试书名.pen"
    loaded = storage.load(p)
    assert loaded.text == "你好\n世界"
    assert loaded.title == "测试/书名"
    assert loaded.pages == 3
    assert loaded.paper == "xuan"


def test_rename_moves_file(tmp_path):
    doc = PenDocument(title="旧名", text="abc", pages=1)
    p1 = storage.save(doc, tmp_path)
    doc.title = "新名"
    p2 = storage.save(doc, tmp_path)
    assert p2.name == "新名.pen"
    assert p2.exists()
    assert not p1.exists()
    assert doc.path == p2


def test_duplicate_title_gets_suffix(tmp_path):
    d1 = PenDocument(title="同名", text="a")
    d2 = PenDocument(title="同名", text="b")
    p1 = storage.save(d1, tmp_path)
    p2 = storage.save(d2, tmp_path)
    assert p1 != p2
    assert p1.exists() and p2.exists()


def test_list_and_delete(tmp_path):
    d1 = PenDocument(title="甲", text="1")
    d2 = PenDocument(title="乙", text="2")
    storage.save(d1, tmp_path)
    storage.save(d2, tmp_path)
    docs = storage.list_documents(tmp_path)
    assert {d.title for d in docs} == {"甲", "乙"}
    storage.delete(docs[0])
    assert len(storage.list_documents(tmp_path)) == 1


def test_atomic_backup(tmp_path):
    doc = PenDocument(title="备份", text="v1")
    p = storage.save(doc, tmp_path)
    doc.text = "v2"
    storage.save(doc, tmp_path)
    bak = p.with_suffix(".pen.bak")
    assert bak.exists()
    assert "v1" in bak.read_text(encoding="utf-8")


def test_history_backup(tmp_path):
    import os
    import time

    doc = PenDocument(title="历史", text="v1")
    p = storage.save(doc, tmp_path)
    doc.text = "v2"
    storage.save(doc, tmp_path)
    hist = tmp_path / ".history" / doc.id
    files = sorted(hist.glob("*.pen"))
    assert len(files) == 1
    old = time.time() - 7200
    os.utime(files[0], (old, old))
    doc.text = "v3"
    storage.save(doc, tmp_path)
    assert len(list(hist.glob("*.pen"))) == 2
