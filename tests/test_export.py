from pathlib import Path

from pypdf import PdfReader

from focuspen.config import PAPER_KEYS
from focuspen.core.export import export_document
from focuspen.core.model import PenDocument


def test_export_basic(tmp_path: Path):
    doc = PenDocument(title="导出测试", text="专注记测试。\nHello 123.", pages=1)
    out = export_document(doc, tmp_path / "out.pdf")
    assert out.exists() and out.stat().st_size > 10000
    reader = PdfReader(str(out))
    assert len(reader.pages) == 1
    text = "".join(p.extract_text() or "" for p in reader.pages)
    flat = "".join(text.split())
    assert "专注记测试" in flat
    assert "Hello123." in flat
    fonts = reader.pages[0]["/Resources"]["/Font"]
    assert len(fonts) >= 1


def test_export_page_numbers(tmp_path: Path):
    from focuspen.settings import Settings

    s = Settings(tmp_path / "settings.json")
    s.set("page_numbers.format", "fraction")
    s.set("page_numbers.position", "bottom_right")
    doc = PenDocument(title="页码", text="第一页\f第二页", pages=1)
    out = export_document(doc, tmp_path / "pn.pdf", s)
    reader = PdfReader(str(out))
    assert len(reader.pages) == 2
    text = ("".join(p.extract_text() or "" for p in reader.pages)).replace("\n", "")
    flat = "".join(text.split())
    assert "1/2" in flat and "2/2" in flat


def test_export_paper_has_no_gradient_artifacts(tmp_path: Path):
    import fitz
    from focuspen.settings import Settings

    s = Settings(tmp_path / "settings.json")
    for key, base in (("xuan", (248, 242, 226)), ("vintage", (242, 230, 206))):
        doc = PenDocument(
            title=f"纸-{key}",
            text="滕王阁序\n豫章故郡，洪都新府。" * 10,
            pages=1,
            paper=key,
        )
        out = export_document(doc, tmp_path / f"{key}.pdf", s)
        raw = out.read_bytes()
        assert b"/Shading" not in raw
        page = fitz.open(out)[0]
        pix = page.get_pixmap(dpi=72)
        px = pix.pixel(5, 100)
        assert all(abs(a - b) <= 12 for a, b in zip(px, base))


def test_export_dpi_and_fiber_settings(tmp_path: Path):
    from focuspen.settings import Settings

    s = Settings(tmp_path / "settings.json")
    s.set("export_dpi", 1200)
    s.set("export_texture", "fiber")
    s.set("export_border", False)
    doc = PenDocument(title="高清", text="宣纸纤维。" * 40, pages=1, paper="xuan")
    out = export_document(doc, tmp_path / "fiber.pdf", s)
    assert out.exists() and out.stat().st_size > 8000
    assert b"/Shading" not in out.read_bytes()
    text = "".join(p.extract_text() or "" for p in PdfReader(str(out)).pages)
    assert "宣纸纤维" in "".join(text.split())


def test_export_vertical(tmp_path: Path):
    doc = PenDocument(
        title="竖排导出",
        text="一二三四五六七八九十" * 20,
        pages=1,
        writing_mode="vertical",
    )
    out = export_document(doc, tmp_path / "vertical.pdf")
    assert out.exists() and out.stat().st_size > 8000
    reader = PdfReader(str(out))
    assert len(reader.pages) >= 1
    text = "".join(p.extract_text() or "" for p in reader.pages)
    flat = "".join(text.split())
    assert "一二三" in flat


def test_export_pages_and_papers(tmp_path: Path):
    for key in PAPER_KEYS:
        doc = PenDocument(
            title=f"纸-{key}",
            text="纸的测试。" * 20 + "\f第二页内容。",
            pages=1,
            paper=key,
        )
        out = export_document(doc, tmp_path / f"{key}.pdf")
        reader = PdfReader(str(out))
        assert len(reader.pages) == 2
        assert out.stat().st_size > 8000
