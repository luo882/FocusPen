import time

from focuspen.core.layout import LayoutEngine
from focuspen.ui.fonts import BOOK


def make_engine(px=24):
    return LayoutEngine(BOOK.make_font("wenkai", px), px)


def test_empty_document():
    e = make_engine()
    L = e.build("", 1)
    assert len(L.pages) == 1
    assert len(L.pages[0].lines) == 1
    assert L.caret(0)[0] == 0
    assert 0 in L.carets


def test_min_pages_and_newline():
    e = make_engine()
    L = e.build("一二三\n", 3)
    assert len(L.pages) == 3
    y0 = L.caret(0)[2]
    y1 = L.caret(4)[2]
    assert y1 > y0
    assert abs((y1 - y0) - e.pitch) < 0.01


def test_vertical_columns_right_to_left():
    engine = LayoutEngine(BOOK.make_font("wenkai", 24), 24, vertical=True)
    layout = engine.build("一二三四五六七八九十" * 10, 1)
    assert layout.vertical is True
    assert len(layout.pages) == 1
    lines = layout.pages[0].lines
    assert len(lines) >= 2
    first, second = lines[0], lines[1]
    assert first.glyphs[0].x > second.glyphs[0].x
    assert first.glyphs[0].y < first.glyphs[1].y
    assert first.start == 0 and second.start == first.end
    assert layout.caret(0)[2] < layout.caret(1)[2]


def test_vertical_page_break():
    engine = LayoutEngine(BOOK.make_font("wenkai", 24), 24, vertical=True)
    text = "字" * (engine.columns_per_page * engine.chars_per_col + 5)
    layout = engine.build(text, 1)
    assert len(layout.pages) == 2
    pages = [(g.page if g else -1) for g in layout.glyphs]
    assert pages[0] == 0 and pages[-1] == 1


def test_chinese_wrap():
    e = make_engine()
    L = e.build("字" * 120, 1)
    lines = [ln for p in L.pages for ln in p.lines]
    assert len(lines) > 1
    assert all(len(ln.glyphs) <= 26 for ln in lines)
    assert sum(len(ln.glyphs) for ln in lines) == 120


def test_latin_word_wrap():
    e = make_engine()
    text = ("handwriting " * 30).strip()
    L = e.build(text, 1)
    lines = [ln for p in L.pages for ln in p.lines]
    assert len(lines) > 1
    # 每个非末行都不以半个单词结尾（以空格结尾或整词）
    for ln in lines[:-1]:
        if ln.glyphs and ln.glyphs[-1].ch.isalpha():
            # 允许超长单词被强制断开，但本例的单词很短，不应发生
            assert False, "word split unexpectedly"


def test_no_punctuation_at_line_start():
    e = make_engine()
    text = "字" * 26 + "，" + "字" * 10
    L = e.build(text, 1)
    lines = [ln for p in L.pages for ln in p.lines]
    for ln in lines[1:]:
        if ln.glyphs:
            assert ln.glyphs[0].ch not in "，。、；：？！）》」』】…—～"


def test_click_and_vertical_move():
    e = make_engine()
    L = e.build("第一行文字\n第二行文字\n第三行", 1)
    idx = e.index_at(L, 0, 90, L.caret(0)[2] + 2)
    assert 0 <= idx <= len("第一行文字")
    down = e.vertical_move(L, 0, 1)
    assert down >= 6


def test_page_overflow():
    e = make_engine()
    L = e.build("字" * 2000, 1)
    assert len(L.pages) > 1
    # 光标在所有页内连续
    last = len("字" * 2000)
    assert L.caret(last)[0] == len(L.pages) - 1


def test_layout_speed():
    e = make_engine()
    text = "专注写作是一件安静的事。\n" * 100
    t0 = time.perf_counter()
    L = e.build(text, 8)
    dt = time.perf_counter() - t0
    assert len(L.pages) >= 8
    assert dt < 0.5
