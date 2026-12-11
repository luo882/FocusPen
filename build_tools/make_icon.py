"""生成应用图标 assets/icon.ico / icon.png。"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
S = 1024


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(len(a)))


def rounded_bg() -> Image.Image:
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for y in range(S):
        c = lerp((46, 47, 55), (19, 20, 24), y / S)
        d.rectangle([0, y, S, y + 1], fill=c)
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([24, 24, S - 24, S - 24], radius=210, fill=255)
    img.putalpha(mask)
    return img


def paper_layer() -> Image.Image:
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # 纸影
    d.rounded_rectangle([214, 172, 846, 896], radius=26, fill=(0, 0, 0, 90))
    d.rounded_rectangle([206, 160, 838, 884], radius=26, fill=(248, 242, 229, 255))
    # 横线
    for y in range(300, 840, 92):
        d.line([246, y, 798, y], fill=(176, 198, 216, 120), width=4)
    # 页边线
    d.line([282, 220, 282, 850], fill=(206, 154, 154, 110), width=4)
    # 装订暗部
    for i in range(46):
        a = int(60 * (1 - i / 46))
        d.line([206 + i, 170, 206 + i, 884], fill=(90, 70, 45, a), width=2)

    # 字
    try:
        fpath = ASSETS / "fonts" / "LXGWWenKai-Regular.ttf"
        font = ImageFont.truetype(str(fpath), 380)
    except Exception:
        font = ImageFont.truetype("C:/Windows/Fonts/simkai.ttf", 380)
    d.text((450, 440), "专", font=font, fill=(28, 28, 34, 255), anchor="mm")

    return img.rotate(5, resample=Image.Resampling.BICUBIC, center=(512, 512))


def draw_pen(img: Image.Image) -> None:
    d = ImageDraw.Draw(img)
    T = (596, 664)
    u = (0.58, -0.815)
    n = (-u[1], u[0])
    L = 440
    w = 23

    def P(t, o=0.0):
        return (T[0] + u[0] * t + n[0] * o, T[1] + u[1] * t + n[1] * o)

    # 影
    shadow = [(T[0] + 10, T[1] + 14)]
    silhouette = [
        P(0, 0), P(96, w * 1.15), P(128, w * 2.1), P(134, w * 2.1),
        P(134, -w * 2.1), P(128, -w * 2.1), P(96, -w * 1.15),
    ]
    shadow_poly = [(x + 12, y + 16) for x, y in silhouette]
    shadow_poly += [P(L, w * 2.0), P(L + 10, 0), P(L, -w * 2.0)]
    d.polygon(shadow_poly, fill=(0, 0, 0, 80))

    # 笔杆
    barrel = [P(126, w * 2.0), P(L - 22, w * 2.0), P(L, w * 1.2),
              P(L + 6, 0), P(L, -w * 1.2), P(L - 22, -w * 2.0), P(126, -w * 2.0)]
    d.polygon(barrel, fill=(30, 30, 36, 255))
    # 高光
    d.line([P(150, -w * 1.3), P(L - 40, -w * 1.3)], fill=(90, 90, 100, 150), width=7)
    # 金环
    d.polygon([P(118, w * 2.02), P(136, w * 2.02), P(136, -w * 2.02), P(118, -w * 2.02)],
              fill=(214, 183, 116, 255))

    # 笔尖
    nib = [P(0, 0), P(66, w * 1.05), P(112, w * 1.95),
           P(118, -w * 1.95), P(66, -w * 1.05)]
    d.polygon(nib, fill=(219, 190, 128, 255))
    d.line([P(14, 0), P(94, 0)], fill=(74, 56, 26, 220), width=5)
    d.ellipse([P(72, -9)[0], P(72, -9)[1], P(72, 9)[0], P(72, 9)[1]],
              fill=(60, 44, 20, 230))


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    img = rounded_bg()
    paper = paper_layer()
    img.alpha_composite(paper)
    draw_pen(img)
    img.save(ASSETS / "icon.png")
    sizes = [16, 24, 32, 48, 64, 128, 256]
    img.save(ASSETS / "icon.ico", sizes=[(s, s) for s in sizes])
    print("icon written", (ASSETS / "icon.ico").stat().st_size)


if __name__ == "__main__":
    main()
