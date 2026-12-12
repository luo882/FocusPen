import time

from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QInputMethodEvent, QKeyEvent, QMouseEvent
from PySide6.QtWidgets import QApplication

from focuspen.core import storage
from focuspen.core.model import PenDocument
from focuspen.ui.editor import EditorWidget


def pump(editor: EditorWidget, timeout: float = 2.0) -> None:
    end = time.time() + timeout
    while time.time() < end:
        editor._tick()
        if not editor._queue and editor._cur is None:
            editor._tick()
            return
        time.sleep(0.005)
    raise AssertionError("animation did not settle")


def make_editor(qapp, settings=None) -> EditorWidget:
    ed = EditorWidget(settings=settings)
    ed.resize(1200, 820)
    ed.show()
    doc = PenDocument(title="测试", text="", pages=2)
    ed.load_document(doc)
    return ed


def test_insert_text_and_save(qapp):
    ed = make_editor(qapp)
    ed.insert_text("你好，世界。")
    assert ed.text == "你好，世界。"
    assert ed.caret == 6
    assert ed.doc.text == ed.text
    pump(ed)
    assert len(ed.layout.pages) == 1


def test_input_method_commit(qapp):
    ed = make_editor(qapp)
    ev = QInputMethodEvent()
    ev.setCommitString("中文输入")
    QApplication.sendEvent(ed, ev)
    assert ed.text == "中文输入"


def test_backspace_and_delete(qapp):
    ed = make_editor(qapp)
    ed.insert_text("abc")
    ed.backspace()
    assert ed.text == "ab"
    ed._set_caret(0, animate=False)
    ed.delete_forward()
    assert ed.text == "b"


def test_undo_redo(qapp):
    ed = make_editor(qapp)
    ed.insert_text("一")
    ed.insert_text("二")
    assert ed.text == "一二"
    ed.undo_action()
    assert ed.text == "一"
    ed.redo_action()
    assert ed.text == "一二"


def test_newline_and_page_overflow(qapp):
    ed = make_editor(qapp)
    ed.insert_text("字" * 1400)
    assert len(ed.layout.pages) > 2
    page = ed.layout.caret(ed.caret)[0]
    assert ed._page_shown == page
    ed.insert_text("\n")
    assert ed.text.endswith("\n")


def test_ime_preedit(qapp):
    ed = make_editor(qapp)
    ev = QInputMethodEvent("hao", [])
    ev.setCommitString("好")
    QApplication.sendEvent(ed, ev)
    assert ed.text == "好"
    assert ed._preedit == "hao"


def test_paper_switch_and_render(qapp):
    ed = make_editor(qapp)
    ed.insert_text("宣纸上写字。")
    ed.apply_paper("xuan")
    assert ed.doc.paper == "xuan"
    pm = ed.grab()
    assert not pm.isNull()
    assert pm.width() == ed.width()


def test_save_reload(tmp_path, qapp):
    doc = PenDocument(title="保存", text="初始", pages=1)
    storage.save(doc, tmp_path)
    doc2 = storage.load(doc.path)
    ed = EditorWidget()
    ed.resize(900, 700)
    ed.load_document(doc2)
    ed.insert_text("追加")
    ed.save_now()
    again = storage.load(doc.path)
    assert again.text.endswith("追加")


def test_rename(tmp_path, qapp):
    doc = PenDocument(title="旧名", text="x", pages=1)
    storage.save(doc, tmp_path)
    ed = EditorWidget()
    ed.load_document(doc)
    ed._rename("新名字")
    assert doc.path.name == "新名字.pen"
    assert doc.path.exists()


def test_preview_toggle(qapp):
    ed = make_editor(qapp)
    assert ed._preview_enabled is True
    ed.set_preview_visible(False)
    assert ed._preview_enabled is False
    ed.set_preview_visible(True)
    assert ed._preview_enabled is True


def test_goto_page(qapp):
    ed = make_editor(qapp)
    ed.insert_text("字" * 600)
    pump(ed)
    assert len(ed.layout.pages) >= 2
    ed.goto_page(1)
    assert ed._page_shown == 1
    assert ed.layout.caret(ed.caret)[0] == 1


def test_page_break_and_goto(qapp):
    ed = make_editor(qapp)
    ed.insert_text("第一页\f第二页")
    assert len(ed.layout.pages) == 2
    ed.goto_page(1)
    assert ed._page_shown == 1
    assert ed.layout.caret(ed.caret)[0] == 1
    assert ed.text.count("\f") == 1


def _mouse(ed, typ, pos, button, buttons):
    return QMouseEvent(
        typ, pos, ed.mapToGlobal(pos), button, buttons,
        Qt.KeyboardModifier.NoModifier,
    )


def _pos_of(ed, index):
    page, x, y = ed.layout.caret(index)
    r = ed._page_rect(page)
    s = ed._page_scale()
    return QPointF(r.left() + x * s, r.top() + y * s)


def _drag_select(ed, a, b):
    ed.mousePressEvent(
        _mouse(ed, QEvent.Type.MouseButtonPress, _pos_of(ed, a),
               Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton)
    )
    ed.mouseMoveEvent(
        _mouse(ed, QEvent.Type.MouseMove, _pos_of(ed, b),
               Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton)
    )
    ed.mouseReleaseEvent(
        _mouse(ed, QEvent.Type.MouseButtonRelease, _pos_of(ed, b),
               Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton)
    )


def test_mouse_selection_delete_and_undo(qapp):
    ed = make_editor(qapp)
    ed.insert_text("第一行文字。\n第二行文字。")
    pump(ed)
    _drag_select(ed, 2, 8)
    sel = ed._selection()
    assert sel is not None
    a, b = sel
    before = ed.text
    ed.delete_forward()
    assert ed.text == before[:a] + before[b:]
    assert ed._selection() is None
    ed.undo_action()
    assert ed.text == before


def test_selection_typing_replaces_and_escape_clears(qapp):
    ed = make_editor(qapp)
    ed.insert_text("第一行文字。\n第二行文字。")
    pump(ed)
    _drag_select(ed, 2, 8)
    a, b = ed._selection()
    before = ed.text
    ed.insert_text("替换")
    assert ed.text == before[:a] + "替换" + before[b:]
    assert ed._selection() is None

    _drag_select(ed, 0, 4)
    assert ed._selection() is not None
    ed.keyPressEvent(
        QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier)
    )
    assert ed._selection() is None


def test_plain_click_has_no_selection(qapp):
    ed = make_editor(qapp)
    ed.insert_text("第一行文字。")
    pump(ed)
    pos = _pos_of(ed, 3)
    ed.mousePressEvent(
        _mouse(ed, QEvent.Type.MouseButtonPress, pos,
               Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton)
    )
    ed.mouseReleaseEvent(
        _mouse(ed, QEvent.Type.MouseButtonRelease, pos,
               Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton)
    )
    assert ed._selection() is None
    assert ed._selecting is False


def test_animating_layer_matches_cached_layer(qapp):
    ed = make_editor(qapp)
    ed.insert_text("测试文字" * 20)
    pump(ed)
    ed._queue.clear()
    ed._cur = None
    ed._ghost = None
    S = ed.devicePixelRatioF() * ed._page_scale()
    layer = ed._page_layer(0, S).toImage()
    anim = ed._animating_layer(0, S).toImage()
    assert layer == anim


def test_shift_arrow_and_select_all(qapp):
    ed = make_editor(qapp)
    ed.insert_text("abcdef")
    pump(ed)
    ed._set_caret(2)
    shift = Qt.KeyboardModifier.ShiftModifier
    ed.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Right, shift))
    ed.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Right, shift))
    assert ed._selection() == (2, 4)
    ed.keyPressEvent(
        QKeyEvent(
            QEvent.Type.KeyPress,
            Qt.Key.Key_A,
            Qt.KeyboardModifier.ControlModifier,
        )
    )
    assert ed._selection() == (0, 6)
    assert ed._selected_text() == "abcdef"


def test_copy_cut_paste(qapp):
    ed = make_editor(qapp)
    ed.insert_text("第一行文字。\n第二行文字。")
    pump(ed)
    _drag_select(ed, 2, 8)
    before = ed.text
    assert ed.copy_selection() is True
    assert QApplication.clipboard().text() == before[2:8]

    ed.cut_selection()
    assert ed.text == before[:2] + before[8:]
    assert QApplication.clipboard().text() == before[2:8]
    ed.undo_action()
    assert ed.text == before

    ed._set_caret(len(ed.text))
    QApplication.clipboard().setText("粘贴内容")
    ed.paste_clipboard()
    assert ed.text.endswith("粘贴内容")
    ed.undo_action()
    assert ed.text == before


def test_find_navigation_and_wrap(qapp):
    ed = make_editor(qapp)
    ed.insert_text("甲乙甲丙甲乙")
    pump(ed)
    ed.show_find(False)
    assert ed.find_bar.isVisible()
    ed.find_bar.find_edit.setText("甲")
    assert len(ed._find_matches) == 3
    assert ed._find_index == 0
    ed._find_next(1)
    assert ed._find_index == 1
    ed._find_next(1)
    assert ed._find_index == 2
    ed._find_next(1)
    assert ed._find_index == 0
    ed._find_next(-1)
    assert ed._find_index == 2
    ed._close_find()
    assert not ed.find_bar.isVisible()
    assert ed._find_matches == []


def test_find_replace_current_and_all(qapp):
    ed = make_editor(qapp)
    ed.insert_text("甲乙甲丙甲乙")
    pump(ed)
    ed.show_find(True)
    ed.find_bar.find_edit.setText("甲")
    ed.find_bar.replace_edit.setText("X")
    ed._replace_current()
    assert ed.text.count("甲") == 2 and "X" in ed.text
    ed.undo_action()
    assert ed.text == "甲乙甲丙甲乙"

    ed.show_find(False)
    ed.find_bar.find_edit.setText("甲")
    ed.find_bar.replace_edit.setText("赵")
    ed._replace_all()
    assert ed.text == "赵乙赵丙赵乙"
    ed.undo_action()
    assert ed.text == "甲乙甲丙甲乙"


def test_find_case_sensitivity(qapp):
    ed = make_editor(qapp)
    ed.insert_text("Apple apple")
    pump(ed)
    ed.show_find(False)
    ed.find_bar.find_edit.setText("Apple")
    assert len(ed._find_matches) == 2
    ed.find_bar.chk_case.setChecked(True)
    assert len(ed._find_matches) == 1


def test_sentence_bounds(qapp):
    ed = make_editor(qapp)
    ed.insert_text("第一句。第二句！第三句？")
    pump(ed)
    a, b = ed._sentence_bounds(1)
    assert ed.text[a:b] == "第一句。"
    a, b = ed._sentence_bounds(5)
    assert ed.text[a:b] == "第二句！"


def test_vertical_writing_mode(qapp):
    ed = make_editor(qapp)
    text = "一二三四五六七八九十" * 5
    ed.insert_text(text)
    pump(ed)
    assert not ed.layout.vertical
    ed.set_writing_mode("vertical")
    assert ed.layout.vertical is True
    assert ed.doc.writing_mode == "vertical"
    lines = ed.layout.pages[0].lines
    assert len(lines) >= 2
    assert lines[0].glyphs[0].x > lines[1].glyphs[0].x
    assert ed.text == text
    pm = ed.rail.grab()
    assert not pm.isNull()
    ed.set_writing_mode("horizontal")
    assert not ed.layout.vertical


def test_pen_trajectory_modes(qapp):
    import tempfile
    from pathlib import Path

    from focuspen.settings import Settings
    from focuspen.core.strokes import STROKES

    assert STROKES.has("永")
    with tempfile.TemporaryDirectory() as d:
        s = Settings(Path(d) / "settings.json")
        s.set("pen_trajectory", "order")
        ed = make_editor(qapp, s)
        ed.insert_text("永")
        assert ed._queue
        item = list(ed._queue)[0]
        assert len(item.strokes) == 5
        pump(ed)
        assert ed.text == "永"

        s.set("pen_trajectory", "off")
        ed.reload_settings()
        ed.insert_text("字")
        assert not ed._queue
        assert ed.text == "永字"

        s.set("pen_trajectory", "classic")
        ed.reload_settings()
        ed.insert_text("法")
        assert ed._queue and not list(ed._queue)[0].strokes


def test_delete_page(qapp):
    ed = make_editor(qapp)
    ed.insert_text("甲\f乙\f丙")
    assert len(ed.layout.pages) == 3
    ed.delete_page(1)
    assert ed.text == "甲\f丙"
    assert len(ed.layout.pages) == 2
    ed.delete_page(1)
    assert ed.text == "甲"
    assert len(ed.layout.pages) == 1
    ed.delete_page(0)
    assert ed.text == ""
    assert len(ed.layout.pages) == 1


def test_delete_empty_and_edge_pages(qapp):
    ed = make_editor(qapp)
    ed.insert_text("甲\f\f乙")
    assert len(ed.layout.pages) == 3
    ed.delete_page(1)  # 空页
    assert ed.text == "甲乙"
    assert len(ed.layout.pages) == 1

    ed2 = make_editor(qapp)
    ed2.insert_text("甲\f乙")
    ed2.delete_page(0)
    assert ed2.text == "乙"
    assert len(ed2.layout.pages) == 1


def test_copy_page(qapp):
    ed = make_editor(qapp)
    ed.insert_text("甲\f乙")
    ed.copy_page(0)
    assert ed.text == "甲\f甲\f乙"
    assert len(ed.layout.pages) == 3


def test_insert_blank_page(qapp):
    ed = make_editor(qapp)
    ed.insert_text("甲\f乙")
    ed.insert_blank_page(0, before=False)
    assert ed.text == "甲\f\f乙"
    assert len(ed.layout.pages) == 3
    ed2 = make_editor(qapp)
    ed2.insert_text("甲\f乙")
    ed2.insert_blank_page(1, before=True)
    assert ed2.text == "甲\f\f乙"
    assert len(ed2.layout.pages) == 3


def test_page_operations_undo(qapp):
    ed = make_editor(qapp)
    ed.insert_text("甲\f乙\f丙")
    ed.delete_page(1)
    assert ed.text == "甲\f丙"
    ed.undo_action()
    assert ed.text == "甲\f乙\f丙"


def test_toggle_preview_shows_rail_in_auto(qapp):
    ed = make_editor(qapp)
    assert ed._preview_mode == "auto"
    assert not ed.rail.isVisible()
    ed.toggle_preview()
    assert ed.rail.isVisible() is True
    assert ed._rail_manual is True
    ed.toggle_preview()
    assert ed.rail.isVisible() is False
    assert ed._rail_manual is False


def test_preview_mode_auto_default_hides_rail(qapp):
    ed = make_editor(qapp)
    assert ed._preview_mode == "auto"
    assert ed.rail.isVisible() is False
    ed.set_preview_visible(False)
    assert ed.rail.isVisible() is False
    ed.set_preview_visible(True)


def test_preview_mode_fixed_and_hidden(qapp):
    from focuspen.settings import Settings
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as d:
        s = Settings(Path(d) / "settings.json")
        s.set("preview_mode", "fixed")
        ed = make_editor(qapp, s)
        assert ed._preview_mode == "fixed"
        assert ed.rail.isVisible() is True
        s.set("preview_mode", "hidden")
        ed.reload_settings()
        assert ed.rail.isVisible() is False


def test_apply_font(qapp):
    ed = make_editor(qapp)
    ed.insert_text("永字八法")
    ed.apply_font("brush")
    assert ed.doc.font == "brush"
    assert ed.text == "永字八法"
    assert ed.layout is not None
    ed.apply_font("wenkai")
    assert ed.doc.font == "wenkai"


def test_rail_render(qapp):
    ed = make_editor(qapp)
    ed.insert_text("字" * 300)
    pm = ed.rail.grab()
    assert not pm.isNull()
    assert pm.width() > 0 and pm.height() > 0


def test_scroll_spread_single_modes(tmp_path, qapp):
    from focuspen.settings import Settings

    s = Settings(tmp_path / "settings.json")
    ed = make_editor(qapp, s)
    ed.insert_text("第一页内容\f第二页内容\f第三页内容")
    assert len(ed.layout.pages) == 3
    assert len(ed._page_rects()) == 3
    s.set("view_mode", "spread")
    ed.reload_settings()
    assert len(ed._page_rects()) == 3
    s.set("view_mode", "single")
    ed.reload_settings()
    rects = ed._page_rects()
    assert sum(1 for r in rects if r is not None) == 1
    s.set("view_mode", "scroll")
    ed.reload_settings()
    assert not ed.grab().isNull()


def test_click_page_mapping(tmp_path, qapp):
    from focuspen.settings import Settings

    s = Settings(tmp_path / "settings.json")
    ed = make_editor(qapp, s)
    ed.insert_text("第一页\f第二页")
    rects = ed._page_rects()
    p2 = rects[1].translated(0, -ed._scroll)
    hit = ed._page_at_pos(p2.center())
    assert hit is not None and hit[0] == 1


def test_reading_mode_blocks_editing(tmp_path, qapp):
    from focuspen.settings import Settings

    s = Settings(tmp_path / "settings.json")
    ed = make_editor(qapp, s)
    ed.insert_text("原始")
    ed.toggle_reading()
    assert ed._reading_mode
    ed.insert_text("不应写入")
    assert ed.text == "原始"
    ed.toggle_reading()
    assert not ed._reading_mode


def test_rail_side_and_size(tmp_path, qapp):
    from focuspen.settings import Settings

    s = Settings(tmp_path / "settings.json")
    ed = make_editor(qapp, s)
    s.set("thumb_size", "large")
    s.set("rail_side", "right")
    ed.reload_settings()
    assert ed.rail.width() == ed.rail.SIZES["large"][0]
    assert ed.rail.geometry().right() >= ed.width() - 2


def test_pen_angle_and_night(tmp_path, qapp):
    from focuspen.settings import Settings

    s = Settings(tmp_path / "settings.json")
    ed = make_editor(qapp, s)
    ed.insert_text("夜")
    s.set("pen.angle", 60)
    s.set("pen.direction", "left")
    s.set("pen.type", "pencil")
    s.set("pen.ink", "blue")
    s.set("night", True)
    ed.reload_settings()
    ed._pen_alpha = 1.0
    assert not ed.grab().isNull()


def test_auto_pages_start_at_one(tmp_path, qapp):
    from focuspen.settings import Settings

    s = Settings(tmp_path / "settings.json")
    ed = EditorWidget(settings=s)
    ed.resize(1000, 760)
    doc = PenDocument(title="自动页", text="一点字", pages=8)
    ed.load_document(doc)
    assert len(ed.layout.pages) == 1
    assert doc.pages == 1


def test_all_fonts_switch(qapp):
    from focuspen.config import FONT_CHOICES

    ed = make_editor(qapp)
    ed.insert_text("永字八法")
    for key in FONT_CHOICES:
        ed.apply_font(key)
        assert ed.doc.font == key
        assert ed.text == "永字八法"
    ed.apply_font("wenkai")


def test_settings_page_numbers_off(tmp_path, qapp):
    from focuspen.settings import Settings

    s = Settings(tmp_path / "settings.json")
    ed = make_editor(qapp, s)
    ed.insert_text("页码")
    s.set("page_numbers.show", False)
    ed.reload_settings()
    assert not ed.grab().isNull()


def test_focus_mode_page_does_not_scroll(tmp_path, qapp):
    from focuspen.settings import Settings

    s = Settings(tmp_path / "settings.json")
    s.set("focus_mode", True)
    ed = make_editor(qapp, s)
    ed.insert_text("第一页\f第二页")
    pump(ed)
    ed.goto_page(0)
    ed._focus_page = 0
    ed._scroll = ed._scroll_target = 120.0
    ed.insert_text("字")
    assert ed._scroll == 120.0
    assert ed._scroll_target == 120.0
    ed.goto_page(1)
    assert ed._page_shown == 1
    assert ed._focus_page == 1
    assert ed._scroll_target != 120.0
