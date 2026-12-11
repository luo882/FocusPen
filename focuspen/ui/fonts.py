"""手写字体加载与 QFont 构造。"""
from __future__ import annotations

from PySide6.QtGui import QFont, QFontDatabase

from ..config import asset_path

FONT_FILES = {
    "wenkai": "LXGWWenKai-Regular.ttf",
    "brush": "MaShanZheng-Regular.ttf",
    "longcang": "LongCang-Regular.ttf",
    "zhimang": "ZhiMangXing-Regular.ttf",
    "liujian": "LiuJianMaoCao-Regular.ttf",
    "pen": "Caveat.ttf",
    "notoserif": "NotoSerifSC-Regular.ttf",
    "notosans": "NotoSansSC-Regular.ttf",
    "zcool": "ZCOOLXiaoWei-Regular.ttf",
    "inter": "Inter-Regular.ttf",
}

# 找不到随包字体时的系统兜底（Windows 中文版自带）
SYSTEM_FALLBACK = ["KaiTi", "STKaiti", "Microsoft YaHei", "SimSun"]


class FontBook:
    def __init__(self):
        self.families: dict[str, str] = {}
        self.available = False

    def load(self) -> None:
        for key, filename in FONT_FILES.items():
            path = asset_path("fonts", filename)
            if not path.exists():
                continue
            fid = QFontDatabase.addApplicationFont(str(path))
            if fid < 0:
                continue
            fams = QFontDatabase.applicationFontFamilies(fid)
            if fams and fams[0].strip():
                self.families[key] = fams[0]
        self.available = bool(self.families)

    def _chain(self, key: str) -> list[str]:
        if key == "pen":
            order = [key, "wenkai", "notosans"]
        elif key in ("inter", "notoserif", "notosans", "zcool"):
            order = [key, "notosans", "wenkai"]
        else:
            order = [key, "wenkai", "notosans"]
        fams = [self.families[k] for k in order if k in self.families]
        if not fams:
            fams = list(self.families.values())
        fams.extend(SYSTEM_FALLBACK)
        # 去重
        out: list[str] = []
        for f in fams:
            if f not in out:
                out.append(f)
        return out

    def make_font(self, key: str, pixel_size: float) -> QFont:
        font = QFont()
        font.setFamilies(self._chain(key))
        font.setPixelSize(max(1, int(round(pixel_size))))
        font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
        return font

    def cache_key(self, key: str) -> str:
        return self.families.get(key) or "fallback"


# 全局单例（QApplication 创建后调用 load）
BOOK = FontBook()
