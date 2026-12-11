"""生成 1 分钟介绍视频：滕王阁序、笔顺、竖排、GitHub 开源地址。

用法：
    python build_tools/make_video.py

依赖：PySide6、numpy、edge-tts、qrcode、ffmpeg。
输出：视频/专注记_介绍_1分钟.mp4
"""
from __future__ import annotations

import math
import os
import shutil
import subprocess
import sys
import time
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TMP = ROOT / "build_tools" / "_video"
VOICE = TMP / "voice"
OUT_DIR = ROOT / "视频"
OUT = OUT_DIR / "专注记_介绍_1分钟.mp4"
URL = "https://github.com/luo882/FocusPen"
W, H, FPS = 1920, 1080, 30
DURATION = 60.0
N_FRAMES = int(DURATION * FPS)

# 旁白与时间轴（秒）
SEGMENTS = [
    "这是一台只用来写字的电子本子。",
    "打开专注记，书架上每一本稿子，都是一张摊开的纸。",
    "它可以横排，也可以像古人一样，从右往左，竖着写。",
    "落笔时，笔尖会沿着真实的笔顺，一笔一笔地写下去。",
    "你可以换字体、换纸，也可以让笔身随着笔画轻轻转动。",
    "写完之后，导出高清晰的 PDF，纸色、格线、页码都在。",
    "没有工具栏，没有字数统计，也没有多余打扰。",
    "专注记是开源软件，代码和安装包都在 GitHub。",
    "地址是 GitHub 点 com，斜杠 luo882，斜杠 FocusPen。",
    "只写字。",
]
STARTS = [0.6, 5.2, 11.4, 17.8, 24.0, 30.6, 37.8, 44.0, 49.8, 56.4]

TITLE_END = 5.2
SHELF_END = 11.4
VIEW_END = 15.0
PEN_END = 17.8
VERT_END = 23.0
HORIZ_END = 30.6
PDF_END = 37.8
QUIET_END = 44.0
GITHUB_START = QUIET_END
GITHUB_END = 49.8
URL_END = 56.4

# 先设置离屏环境和临时目录，再导入项目模块
TMP.mkdir(parents=True, exist_ok=True)
if (TMP / "docs").exists():
    shutil.rmtree(TMP / "docs")
(TMP / "docs").mkdir(parents=True, exist_ok=True)
(TMP / "data").mkdir(parents=True, exist_ok=True)
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["FOCUSPEN_DOCS"] = str(TMP / "docs")
os.environ["FOCUSPEN_DATA"] = str(TMP / "data")
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, Qt  # noqa: E402
from PySide6.QtGui import (  # noqa: E402
    QColor,
    QFont,
    QFontMetrics,
    QImage,
    QLinearGradient,
    QPainter,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PySide6.QtWidgets import QApplication  # noqa: E402

from focuspen.config import asset_path  # noqa: E402
from focuspen.core import storage  # noqa: E402
from focuspen.core.export import export_document  # noqa: E402
from focuspen.core.model import PenDocument  # noqa: E402
from focuspen.core.strokes import STROKES  # noqa: E402
from focuspen.settings import Settings  # noqa: E402
from focuspen.ui.fonts import BOOK  # noqa: E402
from focuspen.ui.main_window import MainWindow  # noqa: E402
from focuspen.ui.pen import draw_pen  # noqa: E402
from focuspen.ui.theme import QSS, ui_font  # noqa: E402

app = QApplication([])
BOOK.load()
app.setStyle("Fusion")
app.setStyleSheet(QSS)
app.setFont(ui_font(13))

PAPER = "#FBF8F1"
INK = "#1C1C22"
MUTED = "#6F6A60"

TEXT_FULL = (
    "滕王阁序\n"
    "豫章故郡，洪都新府。星分翼轸，地接衡庐。襟三江而带五湖，控蛮荆而引瓯越。"
    "物华天宝，龙光射牛斗之墟；人杰地灵，徐孺下陈蕃之榻。"
    "雄州雾列，俊采星驰。台隍枕夷夏之交，宾主尽东南之美。"
    "都督阎公之雅望，棨戟遥临；宇文新州之懿范，襜帷暂驻。"
    "十旬休假，胜友如云；千里逢迎，高朋满座。"
    "腾蛟起凤，孟学士之词宗；紫电清霜，王将军之武库。"
)


# ----------------------------------------------------------------------
# 音频
# ----------------------------------------------------------------------
def build_voice() -> Path:
    VOICE.mkdir(parents=True, exist_ok=True)
    for i, text in enumerate(SEGMENTS, 1):
        mp3 = VOICE / f"{i:02d}.mp3"
        if not mp3.exists():
            subprocess.run(
                [
                    sys.executable, "-m", "edge_tts",
                    "--voice", "zh-CN-XiaoxiaoNeural",
                    "--rate=-8%", "--text", text,
                    "--write-media", str(mp3),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
            )
        wav = VOICE / f"{i:02d}.wav"
        if not wav.exists():
            subprocess.run(
                [
                    "ffmpeg", "-y", "-loglevel", "error",
                    "-i", str(mp3), "-ar", "24000", "-ac", "1",
                    "-sample_fmt", "s16", str(wav),
                ],
                check=True,
            )

    rate = 24000
    total = int(DURATION * rate)
    pcm = bytearray(total * 2)
    for i, start in enumerate(STARTS, 1):
        wav = VOICE / f"{i:02d}.wav"
        with wave.open(str(wav), "rb") as fh:
            data = fh.readframes(fh.getnframes())
        offset = int(start * rate) * 2
        end = min(len(pcm), offset + len(data))
        pcm[offset:end] = data[: end - offset]

    voice_wav = TMP / "voice.wav"
    with wave.open(str(voice_wav), "wb") as fh:
        fh.setnchannels(1)
        fh.setsampwidth(2)
        fh.setframerate(rate)
        fh.writeframes(bytes(pcm))

    mixed = TMP / "audio_mix.wav"
    rain = asset_path("sounds", "rain.wav")
    if rain.exists():
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-i", str(voice_wav), "-stream_loop", "-1", "-i", str(rain),
                "-filter_complex",
                "[1:a]volume=0.055,atrim=0:60,asetpts=PTS-STARTPTS[a1];"
                "[0:a][a1]amix=inputs=2:duration=first:dropout_transition=0[a];"
                "[a]loudnorm=I=-16:TP=-1.5:LRA=11[aout]",
                "-map", "[aout]", "-ar", "48000", "-ac", "2", str(mixed),
            ],
            check=True,
        )
        return mixed
    return voice_wav


# ----------------------------------------------------------------------
# 画布与截图
# ----------------------------------------------------------------------
def desk_image() -> QImage:
    img = QImage(W, H, QImage.Format.Format_RGB32)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    g = QLinearGradient(0, 0, 0, H)
    g.setColorAt(0.0, QColor("#D8D3C9"))
    g.setColorAt(1.0, QColor("#C2BCAF"))
    p.fillRect(QRectF(0, 0, W, H), g)
    glow = QRadialGradient(QPointF(W / 2, H * 0.4), W * 0.65)
    glow.setColorAt(0.0, QColor(255, 249, 238, 40))
    glow.setColorAt(1.0, QColor(255, 249, 238, 0))
    p.fillRect(QRectF(0, 0, W, H), glow)
    p.end()
    return img


def draw_shadow_card(p: QPainter, rect: QRectF, radius: float = 18) -> None:
    for spread, alpha in ((26, 18), (14, 26), (5, 38)):
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(20, 14, 6, alpha))
        p.drawRoundedRect(
            rect.adjusted(-spread, -spread + 16, spread, spread + 16),
            radius + 4, radius + 4,
        )
    p.setPen(QPen(QColor(0, 0, 0, 26), 1))
    p.setBrush(QColor(PAPER))
    p.drawRoundedRect(rect, radius, radius)


def caption(p: QPainter, text: str, alpha: float = 1.0) -> None:
    if alpha <= 0:
        return
    f = ui_font(26)
    fm = QFontMetrics(f)
    w = fm.horizontalAdvance(text) + 46
    r = QRectF(64, H - 118, w, 54)
    p.save()
    p.setOpacity(alpha)
    p.setPen(QPen(QColor(90, 76, 56, 55), 1))
    p.setBrush(QColor(251, 249, 242, 226))
    p.drawRoundedRect(r, 27, 27)
    p.setFont(f)
    p.setPen(QColor(63, 63, 70))
    p.drawText(r, Qt.AlignmentFlag.AlignCenter, text)
    p.restore()


def fade_edges(img: QImage, t: float, start: float, end: float, dur: float = 0.35) -> QImage:
    a = min(1.0, (t - start) / dur if dur > 0 else 1.0, (end - t) / dur if dur > 0 else 1.0)
    if a >= 0.999:
        return img
    out = desk_image()
    p = QPainter(out)
    p.setOpacity(max(0.0, a))
    p.drawImage(0, 0, img)
    p.end()
    return out


def still_frame(
    path: Path,
    t: float,
    start: float,
    end: float,
    caption_text: str = "",
    crop: QRectF | None = None,
    z0: float = 1.0,
    z1: float = 1.05,
) -> QImage:
    img = QImage(str(path))
    u = max(0.0, min(1.0, (t - start) / max(0.001, end - start)))
    e = 1 - (1 - u) ** 3
    z = z0 + (z1 - z0) * e
    if crop is not None:
        src = crop
    else:
        src = QRectF(0, 0, img.width(), img.height())
    out = desk_image()
    p = QPainter(out)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    # 以目标区域中心缩放
    src_w = src.width() / z
    src_h = src.height() / z
    sx = src.center().x() - src_w / 2
    sy = src.center().y() - src_h / 2
    p.drawImage(
        QRectF(0, 0, W, H),
        img,
        QRectF(sx, sy, src_w, src_h),
    )
    caption(p, caption_text)
    p.end()
    return fade_edges(out, t, start, end)


def grab_window(win: MainWindow) -> QImage:
    win.repaint()
    app.processEvents()
    pm = win.grab()
    return pm.toImage().convertToFormat(QImage.Format.Format_RGB888)


def make_docs() -> None:
    samples = [
        ("滕王阁序", "豫章故郡，洪都新府。星分翼轸，地接衡庐。", "xuan", "wenkai", ["古文", "竖排"], True, "vertical"),
        ("面套工艺笔记", "座椅面套的缝线走向，决定了坐垫边缘的贴合度。", "grid", "notosans", ["工作", "工艺"], False, "horizontal"),
        ("周报 · 第四十九周", "本周完成了三版面套打样，重点检查侧翼包覆。", "manuscript", "wenkai", ["工作", "周报"], False, "horizontal"),
        ("读《雪国》", "国境の長いトンネルを抜けると雪国であった。", "xuan", "wenkai", ["读书"], False, "horizontal"),
        ("给你的一封信", "见字如面。上次说的事，我又想了一遍。", "vintage", "liujian", ["私人"], False, "horizontal"),
        ("会议记录", "一、面套新材料打样；二、下周二评审；三、样车排期。", "blank", "zcool", ["工作", "会议"], False, "horizontal"),
        ("夏天的雨", "雨落在铁皮棚上，像很多人在远处鼓掌。", "ruled", "zhimang", ["随笔"], False, "horizontal"),
        ("英文练习", "The quiet hours are the ones that stay.", "ruled", "pen", ["英语"], False, "horizontal"),
    ]
    work = storage.create_folder("工作")
    life = storage.create_folder("生活")
    for i, (title, text, paper, font, tags, pinned, mode) in enumerate(samples):
        folder = work if "工作" in tags else (life if "私人" in tags else "")
        doc = PenDocument(
            title=title, text=text, pages=1 + i, paper=paper,
            font=font, tags=tags, pinned=pinned, folder=folder,
            writing_mode=mode,
        )
        storage.save(doc)
    trashed = PenDocument(title="写坏的一页", text="不要了。", tags=["草稿"])
    storage.save(trashed)
    storage.trash(trashed)


def shot_shelf() -> Path:
    out = TMP / "shelf.png"
    win = MainWindow()
    win.resize(W, H)
    win.show()
    app.processEvents()
    win.shelf.overlay.hide()
    win.shelf.reload()
    win.shelf.set_scope("all")
    win.shelf.grid.reset_scroll()
    time.sleep(0.25)
    app.processEvents()
    grab_window(win).save(str(out))
    win.close()
    app.processEvents()
    return out


def shot_settings() -> tuple[Path, Path]:
    view_out = TMP / "settings_view.png"
    pen_out = TMP / "settings_pen.png"
    doc = PenDocument(
        title="滕王阁序", text=TEXT_FULL, paper="xuan", font="wenkai",
        font_size="large", writing_mode="vertical",
    )
    win = MainWindow()
    win.resize(W, H)
    win.show()
    win.open_document(doc)
    app.processEvents()
    win.editor._preview_mode = "fixed"
    win.editor._apply_rail_visibility()
    win.editor.chrome.hide_now()
    win.show_settings()
    app.processEvents()
    so = win.settings_overlay
    so.tabs.setCurrentIndex(0)
    app.processEvents()
    time.sleep(0.15)
    app.processEvents()
    grab_window(win).save(str(view_out))
    so.tabs.setCurrentIndex(1)
    idx = so.cb_traj.findData("order")
    if idx >= 0:
        so.cb_traj.setCurrentIndex(idx)
    app.processEvents()
    time.sleep(0.4)
    app.processEvents()
    grab_window(win).save(str(pen_out))
    win.close()
    app.processEvents()
    return view_out, pen_out


def shot_pdf() -> Path:
    out = TMP / "pdf.png"
    s = Settings(TMP / "data" / "video_settings.json")
    s.set("export_dpi", 900)
    s.set("export_texture", "clean")
    s.set("export_border", True)
    doc = PenDocument(
        title="滕王阁序", text=TEXT_FULL, paper="xuan", font="wenkai",
        font_size="large",
    )
    pdf = TMP / "preview.pdf"
    export_document(doc, pdf, s)
    import fitz  # PyMuPDF

    page = fitz.open(pdf)[0]
    pix = page.get_pixmap(dpi=150)
    png = TMP / "pdf_page.png"
    pix.save(str(png))
    page_img = QImage(str(png))

    img = desk_image()
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    max_h = H * 0.86
    scale = max_h / page_img.height()
    dw = page_img.width() * scale
    dh = page_img.height() * scale
    x = (W - dw) / 2
    y = (H - dh) / 2
    for spread, alpha in ((24, 22), (12, 30), (4, 40)):
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(20, 14, 6, alpha))
        p.drawRoundedRect(
            QRectF(x - spread, y - spread + 12, dw + spread * 2, dh + spread * 2),
            6, 6,
        )
    p.drawImage(QRectF(x, y, dw, dh), page_img)
    p.end()
    img.save(str(out))
    return out


def shot_quiet() -> Path:
    out = TMP / "quiet.png"
    doc = PenDocument(
        title="滕王阁序", text=TEXT_FULL, paper="xuan", font="wenkai",
        font_size="large", writing_mode="horizontal",
    )
    win = MainWindow()
    win.resize(W, H)
    win.show()
    win.open_document(doc)
    app.processEvents()
    ed = win.editor
    ed._preview_mode = "fixed"
    ed._apply_rail_visibility()
    ed.chrome.hide_now()
    ed._pen_alpha = 0.0
    ed._pen_target = 0.0
    ed._scroll = 0.0
    ed._scroll_target = 0.0
    app.processEvents()
    time.sleep(0.2)
    app.processEvents()
    grab_window(win).save(str(out))
    win.close()
    app.processEvents()
    return out


# ----------------------------------------------------------------------
# 标题 / 片尾
# ----------------------------------------------------------------------
def title_frame(t: float) -> QImage:
    img = desk_image()
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    a = min(1.0, max(0.0, (t - 0.15) / 0.7), max(0.0, (TITLE_END - t) / 0.45))
    p.setOpacity(a)
    card = QRectF(W / 2 - 500, H / 2 - 300, 1000, 600)
    draw_shadow_card(p, card, 24)
    icon = QPixmap(str(asset_path("icon.png")))
    if not icon.isNull():
        p.drawPixmap(
            QRectF(W / 2 - 70, card.top() + 70, 140, 140),
            icon,
            QRectF(icon.rect()),
        )
    p.setFont(BOOK.make_font("wenkai", 124))
    p.setPen(QColor(INK))
    p.drawText(
        QRectF(card.left(), card.top() + 220, card.width(), 150),
        Qt.AlignmentFlag.AlignCenter, "专注记",
    )
    p.setFont(BOOK.make_font("wenkai", 38))
    p.setPen(QColor(63, 63, 70))
    p.drawText(
        QRectF(card.left(), card.top() + 360, card.width(), 60),
        Qt.AlignmentFlag.AlignCenter, "只写字。",
    )
    p.setFont(ui_font(20))
    p.setPen(QColor(MUTED))
    p.drawText(
        QRectF(card.left(), card.top() + 450, card.width(), 40),
        Qt.AlignmentFlag.AlignCenter, "FocusPen 1.4.1  ·  离线  ·  开源",
    )
    draw_pen(
        p, QPointF(card.right() - 90, card.bottom() - 70),
        16, 0.9, angle=38, direction="right", kind="fountain",
    )
    p.end()
    return img


def outro_github(t: float) -> QImage:
    img = desk_image()
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    a = min(1.0, max(0.0, (t - GITHUB_START) / 0.5), max(0.0, (GITHUB_END - t) / 0.35))
    p.setOpacity(a)
    card = QRectF(W / 2 - 470, H / 2 - 230, 940, 460)
    draw_shadow_card(p, card, 22)
    p.setFont(ui_font(24))
    p.setPen(QColor(MUTED))
    p.drawText(
        QRectF(card.left(), card.top() + 70, card.width(), 40),
        Qt.AlignmentFlag.AlignCenter, "开 源",
    )
    p.setFont(BOOK.make_font("inter", 76))
    p.setPen(QColor(INK))
    p.drawText(
        QRectF(card.left(), card.top() + 130, card.width(), 100),
        Qt.AlignmentFlag.AlignCenter, "FocusPen",
    )
    p.setFont(ui_font(24))
    p.setPen(QColor(63, 63, 70))
    p.drawText(
        QRectF(card.left(), card.top() + 250, card.width(), 40),
        Qt.AlignmentFlag.AlignCenter, "代码 · 安装包 · 文档",
    )
    p.setFont(ui_font(18))
    p.setPen(QColor(MUTED))
    p.drawText(
        QRectF(card.left(), card.top() + 310, card.width(), 40),
        Qt.AlignmentFlag.AlignCenter, "MIT License  ·  Fonts OFL  ·  Stroke data ARPHIC PL",
    )
    p.end()
    return img


def outro_url(t: float) -> QImage:
    img = desk_image()
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    a = min(1.0, max(0.0, (t - GITHUB_END) / 0.45), max(0.0, (URL_END - t) / 0.35))
    p.setOpacity(a)
    card = QRectF(W / 2 - 600, H / 2 - 260, 1200, 520)
    draw_shadow_card(p, card, 22)
    p.setFont(ui_font(22))
    p.setPen(QColor(MUTED))
    p.drawText(
        QRectF(card.left() + 70, card.top() + 65, 700, 40),
        Qt.AlignmentFlag.AlignLeft, "开源地址",
    )
    p.setFont(BOOK.make_font("inter", 44))
    p.setPen(QColor(INK))
    p.drawText(
        QRectF(card.left() + 70, card.top() + 120, 760, 70),
        Qt.AlignmentFlag.AlignLeft, URL,
    )
    p.setFont(ui_font(20))
    p.setPen(QColor(MUTED))
    p.drawText(
        QRectF(card.left() + 72, card.top() + 205, 760, 40),
        Qt.AlignmentFlag.AlignLeft, "扫码或访问 GitHub，查看源码与最新安装包",
    )
    qr = QPixmap(str(TMP / "qr.png"))
    if not qr.isNull():
        p.drawPixmap(QRectF(card.right() - 300, card.top() + 100, 220, 220), qr, QRectF(qr.rect()))
    p.setFont(BOOK.make_font("wenkai", 30))
    p.setPen(QColor(63, 63, 70))
    p.drawText(
        QRectF(card.left() + 70, card.bottom() - 110, card.width() - 140, 50),
        Qt.AlignmentFlag.AlignLeft, "只写字。",
    )
    p.end()
    return img


def outro_logo(t: float) -> QImage:
    img = desk_image()
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    a = min(1.0, max(0.0, (t - URL_END) / 0.5), max(0.0, (DURATION - t) / 0.6))
    p.setOpacity(a)
    p.setFont(BOOK.make_font("wenkai", 112))
    p.setPen(QColor(INK))
    p.drawText(
        QRectF(0, H / 2 - 110, W, 140),
        Qt.AlignmentFlag.AlignCenter, "专注记",
    )
    p.setFont(BOOK.make_font("wenkai", 44))
    p.setPen(QColor(63, 63, 70))
    p.drawText(
        QRectF(0, H / 2 + 40, W, 60),
        Qt.AlignmentFlag.AlignCenter, "只写字。",
    )
    p.setFont(BOOK.make_font("inter", 22))
    p.setPen(QColor(MUTED))
    p.drawText(
        QRectF(0, H / 2 + 110, W, 40),
        Qt.AlignmentFlag.AlignCenter, URL,
    )
    p.end()
    return img


# ----------------------------------------------------------------------
# 实拍书写
# ----------------------------------------------------------------------
class LiveClip:
    def __init__(self, vertical: bool, prefix: str, additions: list[tuple[float, str]], start: float, end: float):
        self.vertical = vertical
        self.prefix = prefix
        self.additions = additions
        self.start = start
        self.end = end
        self.t0 = None
        self.next_add = 0
        self.win = None
        self.ed = None

    def setup(self) -> None:
        s = Settings(TMP / "data" / "video_settings.json")
        s.set("pen_trajectory", "order")
        s.set("pen_rotate", True)
        s.set("size_default", "large")
        STROKES.load()
        doc = PenDocument(
            title="滕王阁序", text=self.prefix, paper="xuan", font="wenkai",
            font_size="large", writing_mode="vertical" if self.vertical else "horizontal",
        )
        self.win = MainWindow(s)
        self.win.resize(W, H)
        self.win.show()
        self.win.open_document(doc)
        self.ed = self.win.editor
        self.ed._preview_mode = "fixed"
        self.ed._apply_rail_visibility()
        self.ed.chrome.hide_now()
        self.ed._pen_alpha = 0.0
        self.ed._pen_target = 1.0
        app.processEvents()
        time.sleep(0.2)
        app.processEvents()
        self.t0 = time.perf_counter()

    def frame(self, t: float) -> QImage:
        if self.win is None:
            self.setup()
        rel = t - self.start
        target = self.t0 + rel
        now = time.perf_counter()
        if now < target:
            time.sleep(min(0.05, target - now))
            app.processEvents()
        while self.next_add < len(self.additions) and self.additions[self.next_add][0] <= rel:
            _, chunk = self.additions[self.next_add]
            self.ed.insert_text(chunk)
            self.next_add += 1
        app.processEvents()
        img = grab_window(self.win)
        return self._crop(img, t)

    def _crop(self, img: QImage, t: float) -> QImage:
        page = self.ed._page_rect(0) if self.ed is not None else None
        if page is None:
            return img
        origin = self.ed.mapTo(self.win, QPoint(0, 0))
        pr = page.translated(origin.x(), origin.y())
        u = max(0.0, min(1.0, (t - self.start) / max(0.001, self.end - self.start)))
        if self.vertical:
            cw = pr.width() * 0.78
            ch = cw * 9.0 / 16.0
            x = pr.left() + pr.width() * 0.22
            y = pr.top() + pr.height() * (0.01 + 0.22 * u)
        else:
            cw = pr.width() * 0.92
            ch = cw * 9.0 / 16.0
            x = pr.left() + pr.width() * 0.04
            y = pr.top() + pr.height() * (0.02 + 0.05 * u)
        rect = QRect(int(x), int(y), int(cw), int(ch)).intersected(img.rect())
        if rect.width() < 20 or rect.height() < 20:
            return img
        return img.copy(rect).scaled(
            W, H,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )

    def close(self) -> None:
        if self.win is not None:
            self.win.close()
            self.win = None
            self.ed = None
            app.processEvents()


def build_qr() -> None:
    import qrcode

    qr = qrcode.QRCode(border=1, box_size=10)
    qr.add_data(URL)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#1C1C22", back_color=PAPER).convert("RGB")
    img = img.resize((440, 440))
    img.save(str(TMP / "qr.png"))


# ----------------------------------------------------------------------
def main() -> int:
    TMP.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print("voice...")
    audio = build_voice()
    print("qr...")
    build_qr()
    print("docs...")
    make_docs()
    print("screens...")
    shelf = shot_shelf()
    settings_view, settings_pen = shot_settings()
    pdf_page = shot_pdf()
    quiet = shot_quiet()

    print("render...")
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-", "-i", str(audio),
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
        "-t", str(DURATION), str(OUT),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    vert_prefix = (
        "滕王阁序\n豫章故郡，洪都新府。星分翼轸，地接衡庐。"
        "襟三江而带五湖，控蛮荆而引瓯越。"
    )
    vert_add = "物华天宝，龙光射牛斗之墟；人杰地灵，徐孺下陈蕃之榻。"
    vert_sched = [(i * 0.72, vert_add[i:i + 4]) for i in range(0, len(vert_add), 4)]
    horiz_prefix = (
        "滕王阁序\n豫章故郡，洪都新府。星分翼轸，地接衡庐。"
        "襟三江而带五湖，控蛮荆而引瓯越。"
        "物华天宝，龙光射牛斗之墟；人杰地灵，徐孺下陈蕃之榻。"
    )
    horiz_add = (
        "雄州雾列，俊采星驰。台隍枕夷夏之交，宾主尽东南之美。"
        "都督阎公之雅望，棨戟遥临。"
    )
    horiz_sched = [(i * 0.68, horiz_add[i:i + 5]) for i in range(0, len(horiz_add), 5)]

    live_v = LiveClip(True, vert_prefix, vert_sched, PEN_END, VERT_END)
    live_h = LiveClip(False, horiz_prefix, horiz_sched, VERT_END, HORIZ_END)

    try:
        for idx in range(N_FRAMES):
            t = idx / FPS
            if t < TITLE_END:
                img = title_frame(t)
            elif t < SHELF_END:
                img = still_frame(shelf, t, TITLE_END, SHELF_END, "书架 · 文件夹 · 标签")
            elif t < VIEW_END:
                img = still_frame(
                    settings_view, t, SHELF_END, VIEW_END,
                    "竖排 · 从右往左", QRectF(210, 120, 1500, 844),
                )
            elif t < PEN_END:
                img = still_frame(
                    settings_pen, t, VIEW_END, PEN_END,
                    "书写轨迹 · 真实笔顺", QRectF(210, 120, 1500, 844),
                )
            elif t < VERT_END:
                img = live_v.frame(t)
                caption_text = "竖排 · 第一列在最右"
                # 直接叠加字幕（live 画面已含纸面）
                if caption_text:
                    p = QPainter(img)
                    caption(p, caption_text)
                    p.end()
            elif t < HORIZ_END:
                img = live_h.frame(t)
                p = QPainter(img)
                caption(p, "真实笔顺 · 笔身随笔画转动")
                p.end()
            elif t < PDF_END:
                img = still_frame(
                    pdf_page, t, HORIZ_END, PDF_END,
                    "A4 · 矢量 · 900 / 1200 DPI",
                    QRectF(320, 60, 1280, 720),
                )
            elif t < QUIET_END:
                img = still_frame(
                    quiet, t, PDF_END, QUIET_END,
                    "没有工具栏 · 没有字数统计", QRectF(260, 50, 1400, 787),
                )
            elif t < GITHUB_END:
                img = outro_github(t)
            elif t < URL_END:
                img = outro_url(t)
            else:
                img = outro_logo(t)

            if img.width() != W or img.height() != H:
                img = img.scaled(
                    W, H, Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            img = img.convertToFormat(QImage.Format.Format_RGB888)
            proc.stdin.write(bytes(img.constBits()))
            if idx % 150 == 0:
                print(f"  {idx}/{N_FRAMES}  t={t:.1f}s")
    finally:
        live_v.close()
        live_h.close()
        proc.stdin.close()
        rc = proc.wait()
    print("done", OUT, "rc", rc, "size", OUT.stat().st_size if OUT.exists() else 0)
    return 0 if rc == 0 else rc


if __name__ == "__main__":
    raise SystemExit(main())
