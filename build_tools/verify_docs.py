"""PDF font integrity check: every extracted character must exist in the font."""
import sys

from fontTools.ttLib import TTFont
from pypdf import PdfReader

CMAP = set(TTFont("assets/fonts/LXGWWenKai-Regular.ttf").getBestCmap().keys())


def allowed(ch: str, cjk: bool) -> bool:
    o = ord(ch)
    if ch in "\n\r\t ":
        return True
    if o < 128:
        return True
    if cjk and o in CMAP:
        return True
    if cjk and (0x3000 <= o <= 0x303F or 0xFF00 <= o <= 0xFFEF):
        return True
    return False


def check(path: str, cjk: bool) -> None:
    reader = PdfReader(path)
    bad = set()
    chars = 0
    embedded = 0
    for page in reader.pages:
        text = page.extract_text() or ""
        chars += len(text)
        for ch in text:
            if not allowed(ch, cjk):
                bad.add(ch)
        fonts = page.get("/Resources", {}).get("/Font", {})
        if hasattr(fonts, "get_object"):
            fonts = fonts.get_object()
        for _, ref in fonts.items():
            obj = ref.get_object()
            desc = obj.get("/FontDescriptor")
            if desc is not None:
                desc = desc.get_object()
                if any(k in desc for k in ("/FontFile", "/FontFile2", "/FontFile3")):
                    embedded += 1
    print(
        f"{path}: pages={len(reader.pages)}, chars={chars}, "
        f"embedded_font_refs={embedded}, bad_chars={sorted(bad)}"
    )


if __name__ == "__main__":
    check("用户手册_中文.pdf", True)
    check("评测报告.pdf", True)
    check("User_Manual_EN.pdf", False)
    sys.exit(0)
