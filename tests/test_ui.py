from focuspen.core import storage
from focuspen.core.model import PenDocument
from focuspen.ui.main_window import MainWindow


def test_open_path(tmp_path, qapp):
    doc = PenDocument(title="打开测试", text="内容", pages=1)
    storage.save(doc, tmp_path)
    win = MainWindow()
    win.open_path(doc.path)
    assert win.editor.doc is not None
    assert win.editor.doc.title == "打开测试"
    assert win.stack.currentWidget() is win.editor


def test_create_document(qapp):
    win = MainWindow()
    win.create_document("新本子", 3, "xuan", "wenkai", "medium")
    assert win.editor.doc.title == "新本子"
    assert win.editor.doc.paper == "xuan"
    assert win.editor.doc.path is not None
    assert win.editor.doc.path.exists()


def test_new_dialog_visible(qapp):
    win = MainWindow()
    win.show()
    win.show_new()
    qapp.processEvents()
    assert win.shelf.overlay.isVisible()
    win.shelf.overlay.hide()
    win.close()


def test_preview_setting_persists(qapp):
    win = MainWindow()
    win.editor.set_preview_visible(False)
    assert win.settings.get("preview_visible") is False
    win.editor.set_preview_visible(True)
    assert win.settings.get("preview_visible") is True


def test_settings_overlay_tabs(qapp):
    win = MainWindow()
    win.show()
    win.show_settings()
    qapp.processEvents()
    assert win.settings_overlay.isVisible()
    for i in range(4):
        win.settings_overlay.tabs.setCurrentIndex(i)
        qapp.processEvents()
    win.settings_overlay.hide()
    win.close()
