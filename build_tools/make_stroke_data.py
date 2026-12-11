"""从 hanzi-writer-data 提取笔顺中线（medians），生成随包数据。

用法：
    npm pack hanzi-writer-data@2.0.1 --registry=https://registry.npmmirror.com
    tar -xzf hanzi-writer-data-2.0.1.tgz
    python build_tools/make_stroke_data.py <解压后的 package 目录>
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "stroke_medians.json"
LIC_DIR = ROOT / "assets" / "licenses"


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: make_stroke_data.py <hanzi-writer-data/package>")
        return 2
    src = Path(sys.argv[1])
    if not src.is_dir():
        print("not a directory:", src)
        return 2

    data: dict[str, list] = {}
    for path in sorted(src.glob("*.json")):
        try:
            item = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        medians = item.get("medians") or []
        if not medians:
            continue
        data[path.stem] = medians

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        json.dumps(data, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    LIC_DIR.mkdir(parents=True, exist_ok=True)
    license_src = src / "ARPHICPL.TXT"
    if license_src.exists():
        shutil.copy2(license_src, LIC_DIR / "ARPHICPL.TXT")
    (LIC_DIR / "stroke-data-NOTICE.txt").write_text(
        "本目录中的 stroke_medians.json 提取自 hanzi-writer-data 2.0.1 的 medians 字段，\n"
        "只保留笔顺中心线坐标，用于书写动画；字形仍由随包字体渲染。\n"
        "源数据采用 ARPHIC Public License，许可全文见同目录 ARPHICPL.TXT。\n"
        "修改日期：2026-12-09。\n",
        encoding="utf-8",
    )
    print(f"{len(data)} chars -> {OUT} ({OUT.stat().st_size / 1024 / 1024:.2f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
