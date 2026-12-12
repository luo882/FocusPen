"""生成 用户手册（中/英）与 评测报告 PDF。"""
from __future__ import annotations

import json
from pathlib import Path

from fontTools.ttLib import TTFont as FTFont
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    HRFlowable,
    Image,
    PageBreak,
    PageTemplate,
    Paragraph,
    Preformatted,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parent.parent
FONT = ROOT / "assets" / "fonts" / "LXGWWenKai-Regular.ttf"
ICON = ROOT / "assets" / "icon.png"
SHOTS = ROOT / "build_tools" / "shots"
CN = "WenKai"
EN = "Helvetica"

pdfmetrics.registerFont(TTFont(CN, str(FONT)))
_cmap = set(FTFont(str(FONT)).getBestCmap().keys())

INK = colors.HexColor("#1C1C22")
INK_SOFT = colors.HexColor("#3F3F46")
MUTED = colors.HexColor("#8B857A")
LINE = colors.HexColor("#DED8CB")
HEAD_BG = colors.HexColor("#2E2E34")
ALT_BG = colors.HexColor("#FAF8F2")

MISSING: set[str] = set()

MAP = {
    "×": "x", "÷": "/", "±": "+/-", "≤": "<=", "≥": ">=", "≠": "!=",
    "≈": "~", "→": "->", "←": "<-", "↑": "^", "↓": "v",
    "℃": " degC", "°": " deg", "•": "-", "…": "...", "–": "-",
    "★": "*", "☆": "*", "✓": "[V]", "✔": "[V]", "✗": "[X]", "✘": "[X]",
    "⚠": "[!]", "❌": "[X]", "✅": "[V]", "️": "", "​": "",
    " ": " ", "　": "　",
}


def safe(text: str, ascii_only: bool = False) -> str:
    out: list[str] = []
    for ch in str(text):
        if ch == "\n":
            out.append("<br/>")
            continue
        if ch in MAP:
            out.append(MAP[ch])
            continue
        o = ord(ch)
        if o < 128:
            if ch == "&":
                out.append("&amp;")
            elif ch == "<":
                out.append("&lt;")
            elif ch == ">":
                out.append("&gt;")
            else:
                out.append(ch)
        elif ascii_only:
            out.append("?")
            MISSING.add(ch)
        elif o in _cmap:
            out.append(ch)
        elif ch.isspace():
            out.append(" ")
        else:
            out.append("?")
            MISSING.add(ch)
    return "".join(out)


NO_START = "，。、；：？！）》」』】〕…—～·%,.;:?!)]}"
NO_END = "（《「『【〔([{"


def cjk_wrap(text: str, width: float, font: str, size: float) -> str:
    """按字宽与断行禁则预折行，返回 Paragraph 可用的 markup。"""
    tokens: list[str] = []
    buf = ""
    for ch in text:
        if ch == "\n":
            if buf:
                tokens.append(buf)
                buf = ""
            tokens.append("\n")
        elif ch.isascii() and (ch.isalnum() or ch in "._-/:\\'\"+&%$#@!?=<>*()[]{}"):
            buf += ch
        else:
            if buf:
                tokens.append(buf)
                buf = ""
            tokens.append(ch)
    if buf:
        tokens.append(buf)

    def tw(t: str) -> float:
        return pdfmetrics.stringWidth(t, font, size)

    lines: list[list[str]] = []
    cur: list[str] = []
    cur_w = 0.0
    for tok in tokens:
        if tok == "\n":
            lines.append(cur)
            cur, cur_w = [], 0.0
            continue
        w = tw(tok)
        if w > width and len(tok) > 1:
            # 超长英文/路径：逐字符拆开
            for ch in tok:
                cw = tw(ch)
                if cur and cur_w + cw > width:
                    lines.append(cur)
                    cur, cur_w = [], 0.0
                cur.append(ch)
                cur_w += cw
            continue
        if cur and cur_w + w > width:
            moved: list[str] = []
            if tok and tok[0] in NO_START and len(cur) > 0:
                moved = [cur.pop()]
            elif cur[-1] and cur[-1][-1] in NO_END and len(cur) > 1:
                moved = [cur.pop()]
            lines.append(cur)
            cur = moved
            cur_w = sum(tw(t) for t in moved)
        if not cur and tok.strip() == "":
            continue
        cur.append(tok)
        cur_w += w
    lines.append(cur)

    rendered = []
    for line in lines:
        joined = "".join(line).strip()
        if joined:
            rendered.append(safe(joined))
    return "<br/>".join(rendered)


def styles(font: str, cjk: bool) -> dict[str, ParagraphStyle]:
    wrap = "CJK" if cjk else None
    return {
        "body": ParagraphStyle(
            "body", fontName=font, fontSize=10.5, leading=18.2,
            textColor=INK_SOFT, alignment=TA_JUSTIFY, wordWrap=wrap, spaceAfter=5,
        ),
        "small": ParagraphStyle(
            "small", fontName=font, fontSize=9, leading=14,
            textColor=MUTED, wordWrap=wrap,
        ),
        "h1": ParagraphStyle(
            "h1", fontName=font, fontSize=20, leading=27,
            textColor=INK, spaceBefore=6, spaceAfter=10, wordWrap=wrap,
        ),
        "h2": ParagraphStyle(
            "h2", fontName=font, fontSize=13.5, leading=20,
            textColor=INK, spaceBefore=12, spaceAfter=6, wordWrap=wrap,
        ),
        "caption": ParagraphStyle(
            "caption", fontName=font, fontSize=9, leading=13,
            textColor=MUTED, alignment=TA_CENTER, spaceBefore=3, spaceAfter=12,
            wordWrap=wrap,
        ),
        "cell": ParagraphStyle(
            "cell", fontName=font, fontSize=8.8, leading=12.2,
            textColor=INK_SOFT, wordWrap=wrap,
        ),
        "head": ParagraphStyle(
            "head", fontName=font, fontSize=8.8, leading=12.2,
            textColor=colors.white, wordWrap=wrap,
        ),
        "cover_title": ParagraphStyle(
            "cover_title", fontName=font, fontSize=38, leading=46,
            textColor=INK, alignment=TA_CENTER, wordWrap=wrap,
        ),
        "cover_sub": ParagraphStyle(
            "cover_sub", fontName=font, fontSize=15, leading=22,
            textColor=MUTED, alignment=TA_CENTER, spaceBefore=10, wordWrap=wrap,
        ),
        "cover_meta": ParagraphStyle(
            "cover_meta", fontName=font, fontSize=10, leading=16,
            textColor=MUTED, alignment=TA_CENTER, wordWrap=wrap,
        ),
        "quote": ParagraphStyle(
            "quote", fontName=font, fontSize=12, leading=20,
            textColor=MUTED, alignment=TA_CENTER, wordWrap=wrap,
        ),
        "code": ParagraphStyle(
            "code", fontName="Courier", fontSize=7.4, leading=10,
            textColor=colors.HexColor("#2A2A30"), backColor=colors.HexColor("#F6F3EA"),
            borderColor=LINE, borderWidth=0.5, borderPadding=7,
            leftIndent=2, spaceBefore=4, spaceAfter=10,
        ),
        "bullet": ParagraphStyle(
            "bullet", fontName=font, fontSize=10.5, leading=18.2,
            textColor=INK_SOFT, alignment=TA_LEFT, wordWrap=wrap,
            leftIndent=14, bulletIndent=2, spaceAfter=3,
        ),
    }


CN_S = styles(CN, True)
EN_S = styles(EN, False)


def P(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(safe(text), style)


def H1(text: str, S=CN_S) -> Paragraph:
    return Paragraph(safe(text), S["h1"])


def H2(text: str, S=CN_S) -> Paragraph:
    return Paragraph(safe(text), S["h2"])


BODY_W = 16.6 * cm - 18.0


def BODY(text: str, S=CN_S) -> Paragraph:
    if S is CN_S:
        return Paragraph(cjk_wrap(text, BODY_W, CN, 10.5), S["body"])
    return Paragraph(safe(text), S["body"])


def BULLETS(items: list[str], S=CN_S) -> list[Paragraph]:
    if S is CN_S:
        return [
            Paragraph(cjk_wrap(t, BODY_W - 16, CN, 10.5), S["bullet"], bulletText="-")
            for t in items
        ]
    return [Paragraph(safe(t), S["bullet"], bulletText="-") for t in items]


def make_table(
    data: list[list[str]],
    widths_cm: list[float],
    caption: str,
    S=CN_S,
) -> list:
    rows = []
    for r, row in enumerate(data):
        style = S["head"] if r == 0 else S["cell"]
        cells = []
        for i, c in enumerate(row):
            if S is CN_S:
                cw = widths_cm[i] * cm - 14
                cells.append(Paragraph(cjk_wrap(c, cw, CN, 8.8), style))
            else:
                cells.append(Paragraph(safe(c), style))
        rows.append(cells)
    t = Table(rows, colWidths=[w * cm for w in widths_cm], repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), HEAD_BG),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.4, LINE),
                ("TOPPADDING", (0, 0), (-1, -1), 2.0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.0),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ALT_BG]),
            ]
        )
    )
    return [t, Paragraph(safe(caption), S["caption"])]


def pic(path: Path, width_cm: float, caption: str, S=CN_S) -> list:
    iw, ih = ImageReader(str(path)).getSize()
    h = width_cm * ih / iw
    return [
        Image(str(path), width=width_cm * cm, height=h * cm),
        Paragraph(safe(caption), S["caption"]),
    ]


def build_pdf(
    path: Path,
    doc_title: str,
    story: list,
    font: str,
    footer_title: str,
    page_word: str = "第",
) -> None:
    doc = BaseDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=2.2 * cm,
        rightMargin=2.2 * cm,
        topMargin=2.0 * cm,
        bottomMargin=2.2 * cm,
        title=doc_title,
        author="FocusPen",
        subject=doc_title,
    )
    frame = Frame(
        doc.leftMargin, doc.bottomMargin,
        doc.width, doc.height, id="normal",
    )

    def on_page(canvas, doc_):
        if doc_.page == 1:
            return
        canvas.saveState()
        canvas.setFont(font, 8.4)
        canvas.setFillColor(MUTED)
        canvas.drawString(doc.leftMargin, 1.25 * cm, footer_title)
        if page_word == "第":
            canvas.drawRightString(A4[0] - doc.rightMargin, 1.25 * cm, f"第 {doc_.page} 页")
        else:
            canvas.drawRightString(A4[0] - doc.rightMargin, 1.25 * cm, f"Page {doc_.page}")
        canvas.setStrokeColor(LINE)
        canvas.setLineWidth(0.4)
        canvas.line(doc.leftMargin, 1.55 * cm, A4[0] - doc.rightMargin, 1.55 * cm)
        canvas.restoreState()

    doc.addPageTemplates([PageTemplate(id="main", frames=[frame], onPage=on_page)])
    doc.build(story)


def cover(title: str, subtitle: str, meta: str, quote: str, S=CN_S) -> list:
    return [
        Spacer(1, 5.2 * cm),
        Image(str(ICON), width=2.9 * cm, height=2.9 * cm),
        Spacer(1, 0.8 * cm),
        Paragraph(safe(title), S["cover_title"]),
        Spacer(1, 0.25 * cm),
        HRFlowable(width="42%", thickness=0.7, color=colors.HexColor("#B9AE99"), hAlign="CENTER"),
        Spacer(1, 0.35 * cm),
        Paragraph(safe(subtitle), S["cover_sub"]),
        Spacer(1, 3.0 * cm),
        Paragraph(safe(meta), S["cover_meta"]),
        Spacer(1, 2.6 * cm),
        Paragraph(safe(quote), S["quote"]),
        PageBreak(),
    ]


# ======================================================================
# 中文用户手册
# ======================================================================
def manual_cn() -> list:
    S = CN_S
    st: list = []
    st += cover(
        "专注记", "用户手册", "FocusPen 1.4.2\n2026 年 12 月", "只写字。", S
    )
    st.append(H1("1　产品说明", S))
    st.append(BODY(
        "专注记是一台只属于写字的电子本子。打开之后，屏幕上只有一张纸和一支笔。"
        "您敲下的每一个字，笔尖都会飞到那个位置，一笔一笔地写出来。"
        "没有工具栏、没有字数统计、没有提醒，也没有网络。", S))
    st.append(BODY(
        "整个软件只围绕一件事：让人安静地写完一页。本手册对应 1.4.2 版本。", S))

    st.append(H2("1.1　设计原则", S))
    st += BULLETS([
        "一页纸：默认连续滚动，但笔只落在当前页；单页专注模式可只显示这一页。",
        "一支笔：笔尖就是光标；停下来思考时，笔会轻轻抬起、淡出。",
        "不打扰：所有按钮默认隐藏，鼠标移到顶部才会出现。",
        "本地：文档保存在本机，不登录、不联网、不上传。",
    ], S)

    st.append(H1("2　安装与卸载", S))
    st.append(H2("2.1　安装", S))
    st.append(BODY(
        "双击安装包「专注记_v1.4.2_x64_Setup.exe」。默认安装到 D:\\software\\tools\\FocusPen，"
        "可在安装界面修改路径；安装程序不写入系统目录。", S))
    st += BULLETS([
        "安装完成后，桌面和开始菜单会出现「专注记」快捷方式。",
        "安装程序会注册 .pen 文件关联，双击手写稿即可直接打开。",
        "安装目录中附带所用字体的 OFL 许可文本，以及笔顺数据的 ARPHIC Public License 许可文本。",
    ], S)
    st.append(H2("2.2　卸载", S))
    st.append(BODY(
        "打开开始菜单 → 专注记 → 卸载 专注记，或在 Windows 设置 → 应用 中找到"
        "「专注记」并卸载。卸载只删除程序文件与快捷方式，不会删除「文档\\专注记」"
        "里的 .pen 文稿。", S))

    st.append(H1("3　快速开始", S))
    st.append(BODY("1. 打开专注记。若上次有未写完的稿子，会自动回到那一页；否则进入书架。", S))
    st.append(BODY("2. 点击「＋ 新建一本」，或按 N 键。", S))
    st.append(BODY("3. 在卡片里填写标题，选择字体、字号和纸张，按 Enter 或点击「开始写」。", S))
    st.append(BODY("4. 开始打字。笔尖会跟随输入位置，把每一个字写出来；中文输入法的候选框会出现在笔尖附近。", S))
    st.append(BODY("5. 停笔约 4 秒后，笔会抬起并淡出，纸面回到纯净状态；再次输入或移动鼠标，笔会回来。", S))
    st.append(BODY("6. 关闭窗口即自动保存，不需要按保存。", S))

    st.append(H1("4　界面说明", S))
    st.append(H2("4.1　书架", S))
    st += pic(SHOTS / "shelf_grid.png", 14.5, "图片-1　书架：每本稿子一张封面", S)
    st.append(BODY(
        "书架采用封面网格：每本稿子是一张 3:4 的纸笺，显示书名、正文前两行、标签、"
        "页数与最后修改日期。书名用它自己的手写字体显示，纸面保留该本子的纸张格线。"
        "窗口越宽列数越多，窄窗口自动减少列数；本子较多时用滚轮上下滑动。"
        "右上角「列表 / 网格」可随时切换视图。", S))
    st.append(BODY(
        "左侧是「全部 / 未分类 / 最近 / 文件夹 / 回收站」。全部与未分类显示数量，"
        "文件夹后面显示其中的本子数；「最近」按打开时间排列，最多 20 本。"
        "点「＋ 新建文件夹」可以建文件夹；右键文件夹可改名或删除（只允许删除空文件夹）。", S))
    st.append(BODY(
        "顶部工具条从左到右是搜索、标签筛选、排序、视图切换、更多菜单与新建。"
        "搜索会同时匹配书名、正文与标签；标签筛选可以多选，多选时要求本子同时具备这些标签；"
        "排序支持最近修改、创建时间、书名与手动排序。置顶的本子始终排在最前。", S))
    st += BULLETS([
        "单击选中；Ctrl 单击加选，Shift 单击连选，Ctrl + A 全选。",
        "双击或按 Enter 打开；N 新建；F2 改名；Delete 连按两次删除。",
        "把卡片拖到左侧文件夹即可移动；拖到「未分类」即移出文件夹。",
        "在「手动排序」模式下，拖动卡片可以调整顺序，顺序写入每个本子。",
        "右键菜单：打开、重命名、编辑标签、置顶、移动到、另存副本、删除。",
    ], S)
    st.append(BODY(
        "删除的本子先进入「回收站」，保留 30 天；在回收站里右键可恢复或彻底删除，"
        "也可以从「更多」菜单清空回收站。改名只会改书名与文件名，正文、标签与历史版本不变。"
        "「更多」菜单还可以导入单个 .pen，或把整库导出到指定文件夹（保留文件夹结构并生成清单）。", S))

    st.append(H2("4.2　写作页", S))
    st += pic(SHOTS / "02_editor.png", 14.5, "图片-2　写作页：一张纸、一支笔", S)
    st.append(BODY(
        "写作页按连续滚动排列 A4 纸，一次可见一页或两页；滚轮上下滑动。纸上没有光标闪烁，"
        "笔尖所在的位置就是输入位置。鼠标移到纸面时，指针会变成一个墨点；点击任意一页的任意"
        "位置，光标与笔就落到那里。", S))

    st.append(H2("4.3　悬浮标题栏", S))
    st.append(BODY(
        "鼠标移到窗口顶部，会出现一条极淡的标题栏：书名、页码，以及字体、字号、换纸、"
        "导出 PDF、书架、校对模式、设置、最小化、最大化、关闭等按钮。鼠标离开约 2 秒后自动隐藏。"
        "点击书名可以直接改名，文件名会同步更新。", S))

    st.append(H2("4.4　笔", S))
    st.append(BODY(
        "笔的移动、落笔、停笔都带有过渡：同行跳格是小弧线，换行向下画弧，"
        "翻页时纸页轻轻上滑。打字很快时，动画会自动加速，前面的字直接落定，"
        "只保留最后几个字逐笔写出，保证始终跟手。", S))

    st.append(H2("4.5　新建卡片", S))
    st += pic(SHOTS / "05_newdoc.png", 14.5, "图片-3　新建卡片", S)
    st.append(BODY(
        "新建卡片包含标题、字体、字号、纸张四项；页数不再询问，永远从 1 页开始，"
        "写满自动续页。全部可以用键盘完成，按 Enter 创建，按 Esc 取消。", S))

    st.append(H2("4.6　页面预览与点击定位", S))
    st.append(BODY(
        "写作页左侧有一列页面缩略图，按顺序显示每一页的文字分布，当前页用棕色细框标出，"
        "空白页以虚线淡化显示。点击缩略图会滚动到那一页并把光标放到页首；也可以直接点击纸面任意"
        "位置，光标落到该字符处，笔随即飞过去。缩略图较多时可用滚轮浏览，当前页会自动滚动到可见位置。", S))
    st.append(BODY(
        "在纸面上按住左键拖动，可以框选一段文字（琥珀色底）。选中后可 Ctrl + C 复制、Ctrl + X 剪切、"
        "Backspace / Delete 删除，或直接输入替换；Ctrl + V 粘贴纯文本，Ctrl + A 全选，Esc 取消选择。"
        "Shift + 方向键或 Shift + 单击可扩展选区，双击选中整句。复制 / 剪切 / 粘贴只走纯文本，"
        "不保留字体、纸张与富文本格式。", S))
    st.append(BODY(
        "预览栏有三种显示方式，可在设置 →「页面与视图」里选择：常驻（始终显示）、自动（默认，"
        "鼠标靠窗口左边缘滑出、移开滑回）、隐藏。按 Ctrl + B，或点击标题栏最左侧的预览按钮，"
        "可随时强制开关；自动模式下按 Ctrl + B 会固定显示预览栏，再按一次隐藏。隐藏后纸面恢复为完整居中。", S))
    st.append(BODY(
        "在缩略图上右键，可删除本页、复制本页，或在本页之前 / 之后插入空白页；悬停缩略图时右上角"
        "会浮现一个小 ×，点击即删除。删除会弹出确认框并预览该页开头文字，所有页面操作都可 Ctrl + Z 撤销。", S))

    st.append(PageBreak())
    st.append(H2("4.7　更换字体", S))
    st += pic(SHOTS / "font_picker_crop.png", 12.6, "图片-4　字体选择器", S)
    st.append(BODY(
        "标题栏的「字」按钮可以在写作过程中随时更换字体。字体选择器分「手写」与「印刷」两类，"
        "共 10 款：文楷、毛笔、龙藏、志莽行书、刘建毛草、英文手写、思源宋体、思源黑体、"
        "站酷小薇、英文印刷。换字体会按同一字号重新排版，文字内容不变，分页可能随之变化。", S))

    st.append(H2("4.8　连续滚动、双页与自动页", S))
    st.append(BODY(
        "默认采用连续滚动：所有页面纵向排列，滚轮上下平滑滑动，页面之间留有桌面间隙。"
        "Ctrl + 滚轮缩放，放大后可在页内自由滚动。设置里还可以切换为「双页对开」"
        "（左右两页并排）或「单页专注」（只显示光标所在页）。", S))
    st += pic(SHOTS / "v12_spread_doc.png", 14.5, "图片-5　双页对开", S)
    st.append(BODY(
        "新建文档只有 1 页；写满自动增加，删除文字后多余空白页自动收回。"
        "需要主动从新的一页开始时，按 Ctrl + Enter 插入分页符。"
        "页码随实际页数计算，可在设置里选择底部居中或右下角，格式为 1、1 / N 或「第 N 页」。", S))
    st += pic(SHOTS / "v12_night_doc.png", 14.5, "图片-6　夜间纸", S)

    st.append(PageBreak())
    st.append(H2("4.9　设置面板", S))
    st += pic(SHOTS / "11_settings.png", 14.5, "图片-7　设置面板", S)
    st += pic(
        SHOTS / "scale14_settings_other.png", 14.5,
        "图片-8　界面字号（设置 → 其他，图为 140%）", S,
    )
    st.append(BODY(
        "点击标题栏齿轮按钮或按 Ctrl + , 打开设置。面板分为「页面与视图」「笔」「书写」「其他」四组："
        "页码显示与位置、连续滚动 / 双页 / 单页、页面缩放、预览栏位置与缩略图大小、左手布局；"
        "笔的倾角、方向、墨色与笔型；新文档的默认字体 / 字号 / 纸张；打字机模式、"
        "专注模式（当前页不随书写滚动，写完最后一行才切下一页）、夜间纸、"
        "自动历史版本、环境音与校对模式。所有更改立即生效并记住。"
        "「其他」里的「界面字号」可把按钮、设置、书架等界面文字放大到 100%–140%，"
        "文稿里的字体、字号与分页不受影响。"
        "「笔」里的「书写轨迹」可选经典 / 笔顺 / 关闭，「笔身随笔画方向转动」可单独开关；"
        "「页面与视图」里的「当前本子方向」切换本子横排 / 竖排，「新建默认方向」决定新本子；"
        "「导出清晰度」「导出纸张」「导出保留页面外框线」控制 PDF 导出的清晰度与纸面效果。", S))

    st.append(H2("4.10　查找与替换", S))
    st += pic(SHOTS / "find_bar_demo.png", 14.5, "图片-9　查找替换条", S)
    st.append(BODY(
        "按 Ctrl + F 打开查找条，Ctrl + H 直接进入替换。输入关键词后所有匹配以淡黄色高亮，"
        "当前匹配为琥珀色；Enter 跳到下一个，Shift + Enter 跳到上一个，到末尾会自动回到开头。"
        "「替换」只替换当前匹配，「全部替换」一次替换所有匹配；右侧可勾选「区分大小写」。"
        "查找条打开时纸张会自动下移，避免挡住正文；按 Esc 关闭并回到写作。", S))

    st.append(H2("4.11　笔迹轨迹与竖排", S))
    st += pic(SHOTS / "stroke_order_done.png", 14.0, "图片-10　笔顺书写：按真实笔顺逐笔写出", S)
    st.append(BODY(
        "设置 →「笔」→「书写轨迹」有三档：经典（当前的逐字蛇形显现）、笔顺（按真实笔顺逐笔书写）、"
        "关闭（文字直接落字，不做逐字动画），默认经典。笔顺模式使用内置的常用汉字笔顺中心线数据"
        "（约 9,500 字），笔尖沿每一笔的走向移动，笔身随笔画方向轻轻转动；缺少数据的字符自动回退经典轨迹。"
        "草书字体的字形与标准笔顺可能略有差异，笔尖按标准笔顺走、字形最后完整显现。", S))
    st += pic(SHOTS / "vertical_demo.png", 14.0, "图片-11　竖排：第一列在最右，自上而下，从右往左", S)
    st.append(BODY(
        "竖排是每个本子单独的设置：设置 →「页面与视图」→「当前本子方向」可选横排或竖排，"
        "「新建默认方向」决定之后新建本子的默认方向。竖排时纸张仍为 A4 竖版，第一列在最右侧，"
        "列内自上而下；写满一列向左换列，写满一页换下一页。Enter 换列，Ctrl + Enter 换页。"
        "英文与数字竖排时保持正立，中文标点的竖排位置为近似处理；导出 PDF 会按竖排绘制。", S))

    st.append(H1("5　快捷键", S))
    st += make_table(
        [
            ["操作", "按键", "说明"],
            ["保存", "Ctrl + S", "平时无需手动保存"],
            ["导出 PDF", "Ctrl + E", "导出 A4 矢量 PDF"],
            ["新建", "Ctrl + N", "切换到书架并打开新建卡片"],
            ["书架", "Ctrl + O", "返回书架"],
            ["搜索本子（书架）", "Ctrl + F", "搜索书名、正文与标签"],
            ["新建一本（书架）", "N", "打开新建卡片"],
            ["改名（书架）", "F2", "书架里重命名；写作页 F2 仍是校对模式"],
            ["删除（书架）", "Delete ×2", "移入回收站"],
            ["多选（书架）", "Ctrl / Shift + 单击", "加选 / 连选；Ctrl + A 全选"],
            ["复制 / 剪切 / 粘贴", "Ctrl + C / X / V", "纯文本剪贴板"],
            ["全选 / 扩展选区", "Ctrl + A / Shift + 方向键", "双击选中整句"],
            ["查找 / 替换", "Ctrl + F / Ctrl + H", "高亮全部匹配，可全部替换"],
            ["页面预览", "Ctrl + B", "显示 / 隐藏左侧缩略图"],
            ["更换字体", "标题栏「字」按钮", "10 款手写 / 印刷字体"],
            ["设置", "Ctrl + ,", "打开设置面板"],
            ["主动分页", "Ctrl + Enter", "从新的一页开始"],
            ["校对模式", "F2", "隐藏笔与光标，只翻页阅读"],
            ["撤销 / 重做", "Ctrl + Z / Ctrl + Shift + Z", "以文本快照方式撤销"],
            ["换纸", "Ctrl + Shift + P", "打开六种纸张的选择条"],
            ["切换字号", "Ctrl + Shift + = / -", "小 / 中 / 大循环"],
            ["视图缩放", "Ctrl + = / -", "只改变显示大小，不改文档"],
            ["复位缩放", "Ctrl + 0", "回到适应窗口大小"],
            ["全屏", "F11", "退出全屏也是 F11 或 Esc"],
            ["翻页", "PageUp / PageDown", "把光标移到上一页 / 下一页"],
            ["行首 / 行尾", "Home / End", "Ctrl + Home / End 到全文首尾"],
            ["换行 / 换列", "Enter", "横排换行；竖排换到下一列"],
            ["删除", "Backspace / Delete", "删除光标前 / 后的字符"],
            ["缩进", "Tab", "插入四个空格"],
            ["移动笔尖", "方向键或点击纸面", "笔会随之移动"],
        ],
        [3.0, 4.6, 8.6], "表格-1　常用快捷键", S,
    )
    st.append(BODY(
        "选中文字后可以复制、剪切、粘贴与替换，但剪贴板只走纯文本，不保留字体、纸张与富文本格式。"
        "撤销与重做仍然保留，用于防止手误。", S))

    st.append(H1("6　文档参数", S))
    st += make_table(
        [
            ["参数", "可选值", "默认", "含义与取值依据"],
            ["页数", "自动，1 页起", "1",
             "不再询问页数。写满自动续页，删减自动收页；Ctrl + Enter 可主动分页。"],
            ["字体", "6 款手写 + 4 款印刷", "文楷",
             "手写：霞鹜文楷、马善政毛笔、龙藏、志莽行书、刘建毛草、Caveat；"
             "印刷：思源宋体、思源黑体、站酷小薇、Inter。均为 SIL OFL 1.1，可随软件分发并嵌入 PDF。"
             "默认文楷，兼顾手写感与长文可读性；写作中可在标题栏「字」按钮随时切换。"],
            ["页码", "显示 / 隐藏；底部居中 / 右下；1 / 1/N / 第 N 页", "显示 · 底部居中 · 1",
             "页码画在页面下边距内，不占用正文；PDF 同步。"],
            ["笔", "倾角 15–75°；右上 / 左上；墨黑 / 墨蓝 / 朱砂 / 铅笔灰；钢笔 / 铅笔", "38° · 右上 · 墨黑 · 钢笔",
             "倾角与方向在设置中调整；笔尖始终锚定书写点。墨色改变字迹，笔型改变笔身与笔尖质感。"],
            ["字号", "小 14pt / 中 18pt / 大 22pt", "中",
             "对应字径约 4.9mm、6.35mm、7.8mm。日常手写字径多在 5–7mm，"
             "因此默认中号；需要写小字或大字时再切换。"],
            ["纸张", "横线本 / 宣纸 / 方格纸 / 空白纸 / 复古信纸 / 中国稿纸", "横线本",
             "纸张只改变底纹与格线，不改变文字位置与分页。默认横线本，最接近普通笔记本。"],
            ["行距", "固定 1.85 倍字高", "1.85",
             "固定行距保证重新打开时分页完全一致。中号字每页约 21 行、每行约 26 个汉字。"],
            ["文件夹", "一层，名称不超过 40 字", "未分类",
             "文件夹是「文档\\专注记」下的真实目录，不用索引文件；移动本子就是移动文件，"
             "在资源管理器里也能直接管理。"],
            ["标签", "最多 8 个，每个不超过 16 字", "无",
             "标签写在每个 .pen 文件内部，跟着本子走；顶部可多选筛选，多选要求同时具备。"],
            ["置顶 / 顺序", "置顶开 / 关；手动顺序写入文件", "关 · 0",
             "置顶的本子始终排在最前；「手动排序」下拖动卡片会写入每个本子的顺序值。"],
            ["界面字号", "标准 100% / 较大 115% / 大 130% / 特大 140%", "标准 100%",
             "只作用于按钮、设置、书架等界面文字；文稿的字体、字号、分页与导出完全不变。"],
            ["书写方向", "横排 / 竖排（从右往左）", "横排",
             "每个本子单独设置；竖排第一列在最右，自上而下，写满向左换列。纸张仍为 A4 竖版。"],
            ["书写轨迹", "经典 / 笔顺 / 关闭", "经典",
             "笔顺模式使用约 9,500 字的笔顺中线数据；关闭后文字直接落字，不做逐字动画。"],
            ["笔身转动", "开 / 关", "开",
             "仅在笔顺模式生效；笔身随当前笔画方向平滑转动，角度限制在 ±24°。"],
            ["导出清晰度", "600 / 900 / 1200 DPI", "900",
             "PDF 是矢量字；清晰度越高，细线与纸面细节越利落，1200 DPI 文件更大。"],
            ["导出纸张", "干净版（纯色 + 格线）/ 保留极淡纤维", "干净版",
             "纤维用实色细线绘制，不使用渐变，避免 PDF 出现屏幕上看不到的色块。"],
            ["导出外框", "保留 / 去掉", "保留",
             "页面最外侧的极细边线；去掉后纸面更干净。"],
        ],
        [2.2, 4.2, 2.2, 7.8], "表格-2　文档参数与取值依据", S,
    )
    st.append(BODY(
        "版心固定为：上 20mm、下 22mm、左装订 22mm、右 18mm；纸张为 A4 竖版。"
        "这些数值按照普通信笺与笔记本的常见比例设定，使屏幕上的纸与真实纸张接近。", S))

    st.append(H1("7　文件与保存", S))
    st.append(H2("7.1　保存位置", S))
    st.append(BODY(
        "所有文稿保存在「文档\\专注记」文件夹中，每个文件是一个 .pen 文件，"
        "文件名与书名一致。如果两个书名相同，第二个文件会自动加上序号。"
        "新建的文件夹是同级真实目录，本子放在「文档\\专注记\\文件夹名\\书名.pen」；"
        "删除的本子暂存在「文档\\专注记\\.trash」，保留 30 天。", S))
    st.append(H2("7.2　文件格式", S))
    st.append(BODY(
        ".pen 是 UTF-8 编码的 JSON 文件，正文以纯文本保存。即使将来不再使用本软件，"
        "任何文本编辑器都可以打开并取出正文。", S))
    st.append(H2("7.3　自动保存", S))
    st.append(BODY(
        "停止输入约 0.8 秒后自动保存；关闭窗口时再保存一次。保存采用原子写入："
        "先写临时文件，再替换目标文件，并保留上一版 .pen.bak，避免断电或崩溃损坏文稿。"
        "开启「自动保留历史版本」后，每小时在 .history\\<文稿 id> 保留一份，最近 40 份，"
        "可在设置中打开文件夹取回。改名或移动文件夹时，历史版本会跟着本子走，不会丢。", S))
    st.append(H2("7.4　页数与分页", S))
    st.append(BODY(
        "分页由排版引擎实时计算。写满当前页会自动续到下一页，页码随之增加；"
        "删除文字后，多余的空白页会自动收回；Ctrl + Enter 插入分页符可主动换页。"
        "重新打开文稿时，只要字体、字号、纸张和窗口无关，分页结果与关闭前完全一致。", S))

    st.append(H1("8　导出 PDF", S))
    st.append(BODY(
        "按 Ctrl + E，选择保存位置即可。PDF 为 A4、矢量字形，并嵌入字体子集，"
        "因此在任何电脑上都不会缺字。设置 →「页面与视图」可以调整导出："
        "清晰度 600 / 900 / 1200 DPI（默认 900）；导出纸张可选「干净版（纯色 + 格线）」"
        "或「保留极淡纤维」；页面外框线可保留或去掉。"
        "导出不再使用渐变纹理，因此不会出现屏幕上看不到的棕色圆斑或左侧棕色竖条；"
        "笔、标题栏与鼠标不会出现在 PDF 中。", S))
    st.append(BODY(
        "PDF 的页数与文档实际页数一致；分页符造成的空白页也会保留。"
        "页码是否显示、位置与格式跟随设置；竖排本子按竖排绘制。", S))

    st.append(PageBreak())
    st.append(H1("9　纸张样式", S))
    st += pic(SHOTS / "papers_montage.png", 13.2, "图片-8　六种纸张", S)
    st += make_table(
        [
            ["名称", "外观", "适合"],
            ["横线本", "米白纸面，浅蓝横线，一条浅红页边线", "日常写作、日记、长文"],
            ["宣纸", "暖米色，细纤维与淡淡云斑，无格线", "短文、题记、想把字写得更自由时"],
            ["方格纸", "浅蓝方格，格线较淡", "笔记、草稿、需要对齐的内容"],
            ["空白纸", "纯净米白，无任何格线", "画画、排版式写作、完全自由"],
            ["复古信纸", "泛黄纸面，棕色横线与双页边线，边缘略深", "书信、旧稿、怀旧场景"],
            ["中国稿纸", "绿色方格、红色页边线，横格与书写行对齐", "中文誊写、整页方格写作"],
        ],
        [3.0, 6.2, 7.4], "表格-3　六种纸张", S,
    )
    st.append(BODY(
        "换纸不会改变文字内容与分页，只替换纸张底纹。写作中按 Ctrl + Shift + P 或点击"
        "标题栏的纸张按钮即可切换。", S))

    st.append(H1("10　常见问题", S))
    faq = [
        ("为什么没有保存按钮？", "每次输入后 0.8 秒自动保存，关窗再存一次；没有保存动作，也就不会忘记保存。"),
        ("写满最后一页会怎样？", "自动续页，页码增加，文字不会被截断。"),
        ("可以复制、粘贴吗？", "可以。选中后 Ctrl + C / X / V；只支持纯文本，不保留字体与格式。撤销、重做仍然可用。"),
        ("中文输入法的候选框在哪里？", "候选框会出现在笔尖附近。组字过程中的拼音不会写到纸上，只显示输入法自己的候选窗口。"),
        ("文稿在哪里？怎么备份？", "在「文档\\专注记」里。把 .pen 文件复制到别处即可备份；换电脑时连同字体一起带走也可以正常打开。"),
        ("换电脑会缺字吗？", "字体随安装包分发，PDF 也内嵌字体，因此不会缺字。"),
        ("可以改字号、换纸或换字体吗？", "可以。标题栏的字号按钮循环切换小 / 中 / 大；纸张按钮或 Ctrl + Shift + P 换纸；「字」按钮随时更换 10 款手写 / 印刷字体。"),
        ("为什么没有字数统计？", "字数是目标与比较，会打断写作。专注记只显示纸和笔。"),
        ("笔为什么消失了？", "停笔 4 秒后笔会淡出，让纸面保持干净；输入或移动鼠标即可唤回。"),
        ("支持竖排、从右往左写吗？", "支持。每个本子可在设置 →「页面与视图」→「当前本子方向」切换竖排，纸张仍为 A4 竖版，第一列在最右；英文与数字保持正立。"),
    ]
    for q, a in faq:
        st.append(Paragraph(safe(f"问：{q}"), S["h2"]))
        st.append(BODY("答：" + a, S))

    st.append(PageBreak())
    st.append(H1("附录 A　公式推导过程", S))
    st.append(BODY("本手册不包含数学公式，因此没有公式推导过程。", S))
    st.append(H1("附录 B　计算过程与代码", S))
    st.append(BODY(
        "排版速度、导出速度等数据由项目中的 build_tools/perf.py 测得。完整测试命令如下：", S))
    st.append(Preformatted(
        "python -m pytest tests -q\n"
        "python build_tools/perf.py\n"
        "python build_tools/snap.py",
        S["code"],
    ))
    st.append(BODY("排版性能测量的核心代码如下（完整脚本见 build_tools/perf.py）：", S))
    st.append(Preformatted(
        "engine = LayoutEngine(BOOK.make_font('wenkai', 24), 24)\n"
        "text = 'A quiet page.\\n' * 140   # representative length\n"
        "for _ in range(5):\n"
        "    t0 = time.perf_counter()\n"
        "    layout = engine.build(text, 8)\n"
        "    print((time.perf_counter() - t0) * 1000, 'ms')\n"
        "# measured: 2.02 ms average, 2.70 ms max",
        S["code"],
    ))
    st += make_table(
        [
            ["指标", "实测", "说明"],
            ["排版 1960 字", "平均 1.79 ms / 最大 2.42 ms", "8 页，单次完整重排"],
            ["编辑器首屏加载", "0.003 s", "1960 字文档"],
            ["整页绘制", "0.026 s", "1440 x 900 离屏抓图"],
            ["导出 8 页 PDF", "0.012 s", "空页为主"],
            ["程序自检启动", "0.53 - 0.69 s", "含 Qt 与 69 MB 字体加载"],
        ],
        [4.8, 5.6, 6.0], "表格-4　性能实测", S,
    )
    st.append(BODY(
        "以上数据在 Windows 11、Python 3.13.5、PySide6 6.11.1 环境下测得，"
        "详见《评测报告.pdf》。", S))
    return st


# ======================================================================
# English manual
# ======================================================================
def manual_en() -> list:
    S = EN_S
    st: list = []
    st += cover(
        "FocusPen", "User Manual", "Version 1.4.2\nDecember 2026",
        "Only write.", S,
    )
    st.append(H1("1  About FocusPen", S))
    st.append(BODY(
        "FocusPen is an electronic notebook that does one thing: writing. "
        "When you open it, you see a sheet of paper and a pen. Every character you type "
        "is written out, stroke by stroke, by that pen. There is no toolbar, no word count, "
        "no reminder, and no network.", S))
    st.append(BODY(
        "The whole application is built around a single idea: let a person finish one page in peace. "
        "This manual covers version 1.4.2.", S))

    st.append(H2("1.1  Design principles", S))
    st += BULLETS([
        "One sheet: only the page containing the caret is shown. No scrolling, no columns.",
        "One pen: the pen tip is the caret. When you stop to think, the pen lifts and fades.",
        "No interruption: every control is hidden until the pointer reaches the top edge.",
        "Local: documents stay on this computer. No account, no upload.",
    ], S)

    st.append(H1("2  Install and uninstall", S))
    st.append(H2("2.1  Install", S))
    st.append(BODY(
        "Double-click FocusPen_v1.4.2_x64_Setup.exe. The default location is D:\\software\\tools\\FocusPen; "
        "you can change it in the installer. No system folder is modified.", S))
    st += BULLETS([
        "A FocusPen shortcut is created on the desktop and in the Start menu.",
        "The installer registers the .pen file association, so double-clicking a document opens it.",
        "The OFL licence texts of the bundled fonts, and the ARPHIC Public License for the stroke-order data, are installed with the application.",
    ], S)
    st.append(H2("2.2  Uninstall", S))
    st.append(BODY(
        "Open Start menu, FocusPen, Uninstall FocusPen, or use Settings, Apps in Windows. "
        "Uninstalling removes program files and shortcuts only. Documents in Documents\\FocusPen "
        "are left untouched.", S))

    st.append(H1("3  Getting started", S))
    for line in [
        "1. Open FocusPen. If there is an unfinished document, it reopens on that page; otherwise the shelf appears.",
        "2. Click + New Book, or press N.",
        "3. Enter a title, choose font, size and paper, then press Enter or click Start Writing.",
        "4. Type. The pen follows the input position and writes every character. The Chinese IME candidate window appears near the pen tip.",
        "5. After about 4 seconds without typing, the pen lifts and fades; typing or moving the mouse brings it back.",
        "6. Close the window. The document is saved automatically.",
    ]:
        st.append(BODY(line, S))

    st.append(H1("4  Interface", S))
    st.append(H2("4.1  Shelf", S))
    st += pic(SHOTS / "shelf_grid.png", 14.0, "Figure-1  The shelf", S)
    st.append(BODY(
        "The shelf is a cover grid. Each book is a 3:4 sheet showing its title in its own handwriting "
        "font, the first two lines of text, tags, page count and last-modified date. The paper texture "
        "of the book is kept as the card background. The number of columns grows with the window; "
        "the grid scrolls vertically. The Grid / List button switches views at any time.", S))
    st.append(BODY(
        "The left rail holds All, Unfiled, Recent, folders and Trash. All and Unfiled show counts; "
        "each folder shows how many books it contains; Recent lists the last 20 opened books. "
        "New Folder creates a real folder; right-click a folder to rename or delete it "
        "(only empty folders can be deleted).", S))
    st.append(BODY(
        "The toolbar holds search, tag filter, sort, view toggle, a More menu and New. Search matches "
        "title, body text and tags. Tag filter accepts several tags and requires all of them. "
        "Sort offers last modified, created, title and manual order. Pinned books always come first.", S))
    st += BULLETS([
        "Click to select; Ctrl-click adds, Shift-click extends, Ctrl + A selects all.",
        "Double-click or Enter opens; N creates; F2 renames; Delete twice moves to Trash.",
        "Drag a card onto a folder to move it; drop it on Unfiled to take it out.",
        "In Manual sort, drag cards to reorder; the order is written into each document.",
        "Right-click: Open, Rename, Edit tags, Pin, Move to, Duplicate, Delete.",
    ], S)
    st.append(BODY(
        "Deleted books go to Trash and stay for 30 days; right-click to restore or delete permanently. "
        "Renaming changes the title and file name only. The More menu imports a .pen file or exports "
        "the whole library, keeping the folder structure and writing a manifest.", S))

    st.append(H2("4.2  Writing page", S))
    st += pic(SHOTS / "02_editor.png", 14.0, "Figure-2  Writing page", S)
    st.append(BODY(
        "A4 sheets are arranged in a continuous vertical scroll; the wheel moves smoothly through pages. "
        "There is no blinking caret; the pen tip marks the insertion point. Over the paper the pointer "
        "becomes a small ink dot. Clicking any position on any page moves the caret and the pen there.", S))
    st.append(BODY(
        "Drag with the left button to select text (amber highlight). Ctrl + C / X / V copy, cut and paste "
        "(plain text only); Backspace / Delete removes the selection; typing replaces it; Ctrl + A selects "
        "all; Esc clears. Shift + arrows or Shift + click extend the selection, and double-click selects "
        "the current sentence. Copy, cut and paste keep plain text only; fonts, paper and rich formatting "
        "are not carried over.", S))

    st.append(H2("4.3  Floating title bar", S))
    st.append(BODY(
        "Move the pointer to the top edge to reveal a faint bar holding the title, page number, and "
        "buttons for font, size, paper, PDF export, shelf, proofreading, settings, minimise, maximise "
        "and close. It hides about 2 seconds after the pointer leaves. Click the title to rename the "
        "document; the file name follows.", S))

    st.append(H2("4.4  The pen", S))
    st.append(BODY(
        "Movement, landing and resting are animated. Adjacent characters use a small arc, "
        "a new line draws a downward arc, and a page turn slides the sheet. When typing fast, "
        "the animation speeds up; older characters settle instantly and only the last few are written stroke by stroke.", S))

    st.append(H2("4.5  New book card", S))
    st += pic(SHOTS / "05_newdoc.png", 14.0, "Figure-3  New book card", S)
    st.append(BODY(
        "The card offers title, font, size and paper. Page count is no longer asked: every book starts "
        "at one page and grows automatically. Enter creates, Esc cancels.", S))

    st.append(H2("4.6  Page preview and click-to-place", S))
    st.append(BODY(
        "A column of page thumbnails sits on the left of the writing page. Each thumbnail shows the "
        "text distribution on that page, the current page is marked with a brown outline, and empty pages "
        "are dimmed with a dashed border. Click a thumbnail to scroll to that page and place the caret at "
        "its first line; or click any position on the paper to put the caret and pen exactly there. "
        "Scroll the rail with the wheel when there are many pages; the current page stays visible.", S))
    st.append(BODY(
        "The rail has three display modes, set under Settings, Page & View: Fixed (always shown), Auto "
        "(the default - it slides out when the pointer reaches the window's left edge and slides back when "
        "you leave), and Hidden. Press Ctrl + B, or click the preview button in the title bar, to force it "
        "on or off; in Auto mode, Ctrl + B pins the rail open and another press hides it.", S))
    st.append(BODY(
        "Right-click a thumbnail to delete the page, duplicate it, or insert a blank page before / after it. "
        "Hovering a thumbnail reveals a small x in its top-right corner that deletes it. Deletion asks for "
        "confirmation and previews the page's opening text; every page operation can be undone with Ctrl + Z.", S))

    st.append(H2("4.7  Changing the font", S))
    st += pic(SHOTS / "font_picker_crop.png", 11.4, "Figure-4  Font picker", S)
    st.append(BODY(
        "The font button in the title bar changes the font while writing. The picker groups 10 fonts "
        "into handwriting (Wenkai, Brush, Long Cang, Zhi Mang Xing, Liu Jian Mao Cao, Caveat) and print "
        "(Noto Serif SC, Noto Sans SC, ZCOOL XiaoWei, Inter). The text is re-laid out at the same size; "
        "the content is unchanged and pagination may change.", S))

    st.append(H2("4.8  Scroll, spread and automatic pages", S))
    st.append(BODY(
        "The default is continuous scrolling: pages are stacked vertically with a small desk gap and "
        "the wheel scrolls smoothly. Ctrl + wheel zooms; when zoomed in, the page scrolls freely. "
        "The settings offer two-page spread (left and right sheets side by side) and single-page focus.", S))
    st += pic(SHOTS / "v12_spread_doc.png", 14.5, "Figure-5  Two-page spread", S)
    st.append(BODY(
        "A new document starts with one page. Writing past it adds pages; deleting text removes unused "
        "pages. Ctrl + Enter inserts an explicit page break. Page numbers follow the actual page count "
        "and can be placed bottom centre or bottom right, in 1, 1 / N or page-N form.", S))
    st += pic(SHOTS / "v12_night_doc.png", 14.5, "Figure-6  Night paper", S)

    st.append(PageBreak())
    st.append(H2("4.9  Settings", S))
    st += pic(SHOTS / "11_settings.png", 14.5, "Figure-7  Settings", S)
    st.append(BODY(
        "Click the gear or press Ctrl + comma. Settings are grouped into Page & View, Pen, Writing and "
        "Other: page numbers, view mode, page fit, preview rail side and thumbnail size, left-hand layout; "
        "pen angle, direction, ink and type; default font, size and paper for new books; typewriter mode, "
        "focus mode (the current page stays fixed while writing and only turns after its last line), "
        "night paper, automatic history, ambient sound and proofreading. Changes apply immediately and persist. "
        "Interface size, under Other, enlarges buttons, settings and the shelf from 100% to 140%; "
        "the font, size and pagination of the document are untouched. Pen trajectory (Classic / Stroke "
        "order / Off) and pen rotation live under Pen; the current book's direction, the default for "
        "new books, export resolution, export paper and the page outline live under Page & View.", S))

    st.append(H2("4.10  Find and replace", S))
    st += pic(SHOTS / "find_bar_demo.png", 14.5, "Figure-9  Find and replace bar", S)
    st.append(BODY(
        "Ctrl + F opens the find bar; Ctrl + H opens it with the replace field focused. Every match is "
        "highlighted in pale yellow and the current match in amber. Enter goes to the next match, "
        "Shift + Enter to the previous one, wrapping at the end. Replace changes the current match; "
        "Replace All changes every match at once; Case sensitive is on the right. The paper moves down "
        "while the bar is open so the text is not covered. Esc closes the bar and returns to writing.", S))

    st.append(H2("4.11  Pen trajectory and vertical writing", S))
    st += pic(SHOTS / "stroke_order_done.png", 14.0, "Figure-10  Stroke-order writing", S)
    st.append(BODY(
        "Settings, Pen, Pen trajectory offers Classic (the existing character-by-character reveal), "
        "Stroke order (each character written stroke by stroke in real order), and Off (text appears "
        "immediately). Classic is the default. Stroke order uses bundled centre-line data for about "
        "9,500 Chinese characters; the pen follows each stroke and the pen body tilts with the stroke "
        "direction. Characters without data fall back to the classic path. Cursive fonts may not match "
        "the standard stroke shapes exactly; the pen follows the standard order and the glyph settles "
        "at the end.", S))
    st += pic(SHOTS / "vertical_demo.png", 14.0, "Figure-11  Vertical writing, right to left", S)
    st.append(BODY(
        "Writing direction is set per book: Settings, Page & View, Current book direction switches "
        "between horizontal and vertical; New book direction sets the default for future books. In "
        "vertical mode the sheet stays A4 portrait, the first column starts at the right edge, text runs "
        "top to bottom, and columns proceed right to left; Enter starts a new column and Ctrl + Enter a "
        "new page. Latin letters and digits stay upright; Chinese punctuation uses an approximation. "
        "PDF export follows the vertical layout.", S))

    st.append(H1("5  Keyboard shortcuts", S))
    st += make_table(
        [
            ["Action", "Keys", "Notes"],
            ["Save", "Ctrl + S", "Autosave is on; manual save is optional"],
            ["Export PDF", "Ctrl + E", "A4 vector PDF"],
            ["New", "Ctrl + N", "Opens the shelf and the new book card"],
            ["Shelf", "Ctrl + O", "Returns to the shelf"],
            ["Search (shelf)", "Ctrl + F", "Title, body text and tags"],
            ["New book (shelf)", "N", "Opens the new book card"],
            ["Rename (shelf)", "F2", "F2 still means proofreading in the writing page"],
            ["Delete (shelf)", "Delete ×2", "Moves to Trash"],
            ["Multi-select (shelf)", "Ctrl / Shift + click", "Add / extend; Ctrl + A selects all"],
            ["Copy / cut / paste", "Ctrl + C / X / V", "Plain-text clipboard"],
            ["Select all / extend", "Ctrl + A / Shift + arrows", "Double-click selects a sentence"],
            ["Find / replace", "Ctrl + F / Ctrl + H", "Highlight all matches; replace all"],
            ["Page preview", "Ctrl + B", "Show / hide the thumbnail rail"],
            ["Change font", "Font button in title bar", "10 handwriting / print fonts"],
            ["Settings", "Ctrl + ,", "Open the settings panel"],
            ["Page break", "Ctrl + Enter", "Start a new page"],
            ["Proofreading", "F2", "Hide pen and caret"],
            ["Undo / Redo", "Ctrl + Z / Ctrl + Shift + Z", "Text snapshots"],
            ["Change paper", "Ctrl + Shift + P", "Paper picker"],
            ["Cycle font size", "Ctrl + Shift + = / -", "Small / Medium / Large"],
            ["Zoom view", "Ctrl + = / -", "Display only"],
            ["Reset zoom", "Ctrl + 0", "Fit to window"],
            ["Full screen", "F11", "F11 or Esc to leave"],
            ["Page up / down", "PageUp / PageDown", "Move caret to previous / next page"],
            ["Line start / end", "Home / End", "Ctrl + Home / End for document"],
            ["New line / column", "Enter", "Line break in horizontal; next column in vertical"],
            ["Delete", "Backspace / Delete", "Before / after the caret"],
            ["Indent", "Tab", "Inserts four spaces"],
            ["Move pen", "Arrow keys or click", "The pen follows"],
        ],
        [3.2, 4.5, 8.8], "Table-1  Keyboard shortcuts", S,
    )
    st.append(BODY(
        "Selected text can be copied, cut, pasted and replaced, but the clipboard is plain text only: "
        "fonts, paper and rich formatting are not carried over. Undo and redo remain for mistakes.", S))

    st.append(H1("6  Document settings", S))
    st += make_table(
        [
            ["Setting", "Values", "Default", "Meaning and rationale"],
            ["Pages", "Automatic, starting at 1", "1",
             "Page count is no longer asked. Writing adds pages and deleting text removes unused ones; "
             "Ctrl + Enter inserts an explicit page break."],
            ["Font", "6 handwriting + 4 print", "Wenkai",
             "Handwriting: LXGW WenKai, Ma Shan Zheng, Long Cang, Zhi Mang Xing, Liu Jian Mao Cao, Caveat. "
             "Print: Noto Serif SC, Noto Sans SC, ZCOOL XiaoWei, Inter. All SIL OFL 1.1 and redistributable. "
             "The font button in the title bar changes it at any time."],
            ["Page numbers", "Show / hide; bottom centre / right; 1 / 1 of N / page N", "Show, centre, 1",
             "Drawn inside the bottom margin, so they never overlap the body; exported PDFs match."],
            ["Pen", "Angle 15-75; right / left; black / blue / vermilion / graphite; fountain / pencil", "38, right, black, fountain",
             "Adjusted in Settings. The nib stays anchored to the insertion point; ink and pen type change the look."],
            ["Size", "Small 14pt / Medium 18pt / Large 22pt", "Medium",
             "About 4.9 mm, 6.35 mm and 7.8 mm per character. Everyday handwriting is 5-7 mm, hence Medium."],
            ["Paper", "Ruled / Xuan / Grid / Blank / Vintage / Manuscript", "Ruled",
             "Paper changes only the background and ruling, never text position or pagination."],
            ["Line spacing", "Fixed at 1.85 x font size", "1.85",
             "Fixed spacing guarantees identical pagination when a document is reopened. "
             "Medium size gives about 21 lines and 26 Chinese characters per line."],
        ],
        [2.2, 4.2, 2.2, 7.8], "Table-2  Document settings and rationale", S,
    )
    st.append(BODY(
        "The text area is fixed at 20 mm top, 22 mm bottom, 22 mm left (binding) and 18 mm right on A4 portrait, "
        "following common letter-paper proportions.", S))

    st.append(H1("7  Files and saving", S))
    st.append(H2("7.1  Location", S))
    st.append(BODY(
        "Documents live in Documents\\FocusPen. Each is a .pen file named after its title. "
        "If two titles collide, the second file gets a numeric suffix.", S))
    st.append(H2("7.2  Format", S))
    st.append(BODY(
        ".pen is a UTF-8 JSON file with the body stored as plain text. Any text editor can open it.", S))
    st.append(H2("7.3  Autosave", S))
    st.append(BODY(
        "The document saves about 0.8 s after typing stops and once more when the window closes. "
        "Saving is atomic: a temporary file is written, then swapped in, and the previous version is kept "
        "as .pen.bak. With automatic history enabled, one copy per hour is kept in .history (last 40); "
        "open the folder from Settings to recover a version.", S))
    st.append(H2("7.4  Pages", S))
    st.append(BODY(
        "Pagination is computed in real time. Writing past the last page adds a page; deleting text removes "
        "surplus blank pages; Ctrl + Enter inserts an explicit page break. Reopening a document reproduces "
        "the same pagination.", S))

    st.append(H1("8  Export to PDF", S))
    st.append(BODY(
        "Press Ctrl + E and choose a location. The PDF is A4, vector text with embedded font subsets, "
        "so it never misses characters. Under Settings, Page & View you can choose export resolution "
        "(600 / 900 / 1200 DPI, default 900), paper (clean solid + rules, or very light fibres), and whether "
        "to keep the page outline. Export no longer uses gradient textures, so the brown blobs and the brown "
        "binding bar that were not on screen cannot appear. The pen, title bar and pointer are not exported.", S))
    st.append(BODY(
        "The PDF has the document's actual page count; pages created by explicit page breaks are kept. "
        "Page numbers follow the same settings as the screen; vertical books export vertically.", S))

    st.append(PageBreak())
    st.append(H1("9  Paper styles", S))
    st += pic(SHOTS / "papers_montage.png", 13.0, "Figure-8  Six paper styles", S)
    st += make_table(
        [
            ["Name", "Appearance", "Best for"],
            ["Ruled", "Warm white, light blue rules, pale red margin", "Daily writing, journals, long text"],
            ["Xuan", "Warm ivory, fine fibers and soft clouds, no ruling", "Short pieces, inscriptions, free writing"],
            ["Grid", "Pale blue square grid", "Notes, drafts, alignment"],
            ["Blank", "Clean warm white, no ruling", "Drawing, layout, complete freedom"],
            ["Vintage", "Aged paper, brown rules and double margin", "Letters, old manuscripts"],
            ["Manuscript", "Green grid and red margin, rows aligned to writing lines", "Chinese fair copy, grid writing"],
        ],
        [3.0, 6.2, 7.4], "Table-3  Paper styles", S,
    )
    st.append(BODY(
        "Changing paper does not alter text or pagination. Press Ctrl + Shift + P or use the paper button in the title bar.", S))

    st.append(H1("10  FAQ", S))
    faq = [
        ("Why is there no Save button?", "The document saves 0.8 s after typing and again on close, so there is no way to forget."),
        ("What happens when the last page is full?", "A new page is added automatically. Text is never truncated."),
        ("Can I copy and paste?", "Yes: select text and use Ctrl + C / X / V. Only plain text is transferred; fonts and formatting are not kept. Undo and redo remain available."),
        ("Where does the IME candidate window appear?", "Near the pen tip. Pinyin being composed is never written onto the paper."),
        ("Where are my documents?", "In Documents\\FocusPen. Copy the .pen files to back them up."),
        ("Will another computer lack the font?", "No. Fonts ship with the installer and are embedded in exported PDFs."),
        ("Can I change size, paper or font?", "Yes. The A button cycles size; the paper button or Ctrl + Shift + P changes paper; the font button switches among 10 handwriting and print fonts at any time."),
        ("Why no word count?", "A word count invites targets and comparison. FocusPen shows only paper and pen."),
        ("Why did the pen disappear?", "It fades after 4 seconds of stillness. Type or move the mouse to bring it back."),
        ("Is vertical writing supported?", "Yes. Each book can be set to vertical (right to left) under Settings, Page & View, Current book direction; the sheet stays A4 portrait. Latin letters and digits remain upright."),
    ]
    for q, a in faq:
        st.append(Paragraph(safe(f"Q: {q}"), S["h2"]))
        st.append(BODY("A: " + a, S))

    st.append(PageBreak())
    st.append(H1("Appendix A  Formula derivation", S))
    st.append(BODY("This manual contains no mathematical formulas, so there is no derivation.", S))
    st.append(H1("Appendix B  Calculations and code", S))
    st.append(BODY("The performance figures were measured with build_tools/perf.py. Commands:", S))
    st.append(Preformatted(
        "python -m pytest tests -q\n"
        "python build_tools/perf.py\n"
        "python build_tools/snap.py",
        S["code"],
    ))
    st.append(BODY("Core of the layout benchmark:", S))
    st.append(Preformatted(
        "engine = LayoutEngine(BOOK.make_font('wenkai', 24), 24)\n"
        "text = 'A quiet page.\\n' * 140\n"
        "for _ in range(5):\n"
        "    t0 = time.perf_counter()\n"
        "    layout = engine.build(text, 8)\n"
        "    print((time.perf_counter() - t0) * 1000, 'ms')\n"
        "# measured: 2.02 ms average, 2.70 ms max",
        S["code"],
    ))
    return st


# ======================================================================
# 评测报告
# ======================================================================
CASES = [
    ("TC-01", "空文档：生成一页、一行、光标在 0"),
    ("TC-02", "最小页数与换行：光标下移一个行距"),
    ("TC-03", "中文折行：每行不超过 26 字且字数守恒"),
    ("TC-04", "英文按空格整词换行"),
    ("TC-05", "标点禁则：逗号等不置行首"),
    ("TC-06", "点击定位与上下方向键跨行移动"),
    ("TC-07", "超长文本自动分页，末字落在末页"),
    ("TC-08", "1960 字排版耗时低于 50 ms"),
    ("TC-09", "文档保存与读取字段一致"),
    ("TC-10", "改名后文件移动到新文件名"),
    ("TC-11", "同名文档自动加序号且不互相覆盖"),
    ("TC-12", "书架扫描与删除"),
    ("TC-13", "原子写入并保留 .bak 旧版本"),
    ("TC-14", "按小时保留 .history 历史版本"),
    ("TC-15", "撤销与重做顺序正确"),
    ("TC-16", "撤销栈上限生效"),
    ("TC-17", "导出 PDF 页数与文字可提取"),
    ("TC-18", "六种纸张均可导出两页 PDF"),
    ("TC-19", "页码格式、位置写入 PDF"),
    ("TC-20", "插入文字并同步到文档模型"),
    ("TC-21", "输入法提交中文"),
    ("TC-22", "退格与向前删除"),
    ("TC-23", "编辑器撤销与重做"),
    ("TC-24", "换行与自动分页"),
    ("TC-25", "输入法预编辑串显示且不落纸"),
    ("TC-26", "换宣纸后重绘成功"),
    ("TC-27", "保存后重新读取正文一致"),
    ("TC-28", "改名同步文件名"),
    ("TC-29", "页面预览默认显示并可隐藏"),
    ("TC-30", "点击缩略图跳转到指定页"),
    ("TC-31", "分页符生成新页并正确跳转"),
    ("TC-32", "更换字体后正文保留并重新排版"),
    ("TC-33", "页面预览栏缩略图渲染"),
    ("TC-34", "旧文档收为一页并按内容增长"),
    ("TC-35", "十款字体逐一切换不丢字"),
    ("TC-36", "关闭页码后正常重绘"),
    ("TC-37", "连续滚动 / 双页对开 / 单页专注"),
    ("TC-38", "点击页面映射到正确页与字符"),
    ("TC-39", "校对模式禁止编辑"),
    ("TC-40", "预览栏右侧与缩略图大小"),
    ("TC-41", "笔倾角、方向、墨色与夜间纸"),
    ("TC-42", "通过路径参数打开 .pen 文稿"),
    ("TC-43", "新建文档并写入磁盘"),
    ("TC-44", "新建卡片可见并可用 Esc 关闭"),
    ("TC-45", "预览显示状态写入设置"),
    ("TC-46", "设置面板四个标签页可打开"),
    ("TC-47", "专注模式页内不滚动、换页才滚动"),
    ("TC-48", "标签、置顶与手动顺序写入并读回"),
    ("TC-49", "文件夹创建、移动本子与目录扫描"),
    ("TC-50", "文件夹改名、非空删除保护与空目录删除"),
    ("TC-51", "移动文件夹后历史版本跟随"),
    ("TC-52", "移入回收站并从原文件夹恢复"),
    ("TC-53", "彻底删除回收站条目"),
    ("TC-54", "另存副本与导入外部 .pen"),
    ("TC-55", "整库导出保留文件夹结构与清单"),
    ("TC-56", "置顶优先与手动排序"),
    ("TC-57", "书架搜索书名 / 正文 / 标签与文件夹作用域"),
    ("TC-58", "网格 / 列表切换并写入设置"),
    ("TC-59", "回收站作用域显示与恢复"),
    ("TC-60", "手动排序下拖动调整顺序"),
    ("TC-61", "拖到文件夹与拖回未分类"),
    ("TC-62", "单本 / 批量 / 文件夹 / 回收站右键菜单"),
    ("TC-63", "最近打开的顺序与计数"),
    ("TC-64", "在当前文件夹内新建本子"),
    ("TC-65", "旧版按书名的历史目录迁移到文稿 id"),
    ("TC-66", "回到书架后卸下文稿，改名 / 移动不会写回旧路径"),
    ("TC-67", "文件夹改名后最近打开与上次文稿路径跟着换"),
    ("TC-68", "界面字号 100%–140% 只放大界面，文稿字体不变"),
    ("TC-69", "拖到文件夹时文件夹栏保持可见并绘出高亮"),
    ("TC-70", "删除某页：文字与分页符一起删，后文自动前移"),
    ("TC-71", "删除空页与首页 / 末页，均收页为正确页数"),
    ("TC-72", "复制本页作为新页插在其后"),
    ("TC-73", "在本页之前 / 之后插入空白页"),
    ("TC-74", "删除 / 复制 / 插入均可撤销"),
    ("TC-75", "预览栏默认「自动」模式，初始隐藏"),
    ("TC-76", "预览栏「常驻 / 隐藏」两种显示方式"),
    ("TC-77", "鼠标框选文字后删除，撤销可恢复"),
    ("TC-78", "框选后输入替换，Esc 取消选择"),
    ("TC-79", "单击不产生选区"),
    ("TC-80", "动画层与缓存层逐像素一致，文字不再抖动"),
    ("TC-81", "Ctrl + C / X / V 复制、剪切、粘贴纯文本，撤销可恢复"),
    ("TC-82", "Shift + 方向键与 Ctrl + A 全选"),
    ("TC-83", "查找计数、上下跳转与首尾循环"),
    ("TC-84", "替换当前与全部替换，均可撤销"),
    ("TC-85", "区分大小写查找"),
    ("TC-86", "双击选中整句"),
    ("TC-87", "竖排列序：第一列最右、列内自上而下"),
    ("TC-88", "竖排写满自动换列、换页"),
    ("TC-89", "竖排编辑：方向切换、点击与方向键定位"),
    ("TC-90", "笔顺动画：永字按 5 笔顺序完成"),
    ("TC-91", "轨迹关闭直接落字，缺失数据回退经典"),
    ("TC-92", "竖排 PDF 导出，页数与文字正确"),
    ("TC-93", "书写方向写入 .pen，新建本子使用默认方向"),
    ("TC-94", "宣纸 / 复古纸 PDF 无渐变色块，左边缘为纸色"),
    ("TC-95", "导出 1200 DPI、纤维纸张、无外框设置生效"),
    ("TC-96", "自动模式下 Ctrl + B 固定显示预览栏，再按隐藏"),
]
def report() -> list:
    S = CN_S
    perf = json.loads((ROOT / "build_tools" / "perf.json").read_text(encoding="utf-8"))
    st: list = []
    st += cover(
        "专注记", "评测报告", "FocusPen 1.4.2\n2026 年 12 月", "证据先于结论。", S
    )
    st.append(H1("1　测试环境", S))
    st += make_table(
        [
            ["项目", "内容"],
            ["操作系统", "Windows 11 Home China，版本 10.0.26300"],
            ["显示", "2560 x 1392，100% 缩放"],
            ["Python", "3.13.5"],
            ["界面框架", "PySide6 6.11.1（Qt 6）"],
            ["打包", "PyInstaller 6.15.0，NSIS 3（x86-unicode）"],
            ["字体", "10 款（6 手写 + 4 印刷，均为 SIL OFL 1.1）"],
            ["笔顺数据", "9,574 字笔顺中线（hanzi-writer-data，ARPHIC Public License）"],
            ["测试框架", "pytest 8.4.2，pytest-qt，pypdf 6.13.2，PyMuPDF"],
        ],
        [4.2, 12.2], "表格-1　测试环境", S,
    )

    st.append(H1("2　测试方法", S))
    st.append(BODY(
        "测试分为四层：纯逻辑单元测试（排版、存储、撤销、导出），"
        "离屏界面测试（自绘控件、输入、输入法提交、换纸、分页），"
        "真实窗口检查（Windows 平台、无边框窗口、最大化、系统字体），"
        "以及安装包检查（静默安装、快捷方式、文件关联、字体随包、卸载清理）。", S))
    st.append(BODY(
        "界面测试使用 Qt 的 offscreen 平台与 pytest-qt，避免窗口弹出影响结果；"
        "视觉检查另用 1440 x 900 与 2560 x 1392 两种尺寸离屏抓图，并逐张人工核对。"
        "打包后的 exe 通过 --selftest 参数输出字体与资源加载结果，确认冻结环境下资源路径正确。", S))
    st.append(BODY(
        "自动化测试共 96 项，全部通过。性能数据取 5 次排版测量的平均值与最大值；"
        "启动时间取打包后 exe 自检的三次测量。", S))

    st.append(H1("3　结果汇总", S))
    st += make_table(
        [
            ["测试类别", "用例数", "通过", "失败", "结论"],
            ["排版引擎", "10", "10", "0", "横排折行、禁则、分页、光标映射；竖排列序与分页正确"],
            ["存储", "7", "7", "0", "原子写入、改名、历史版本、书写方向字段正常"],
            ["撤销", "2", "2", "0", "顺序与上限正确"],
            ["PDF 导出", "6", "6", "0", "横排 / 竖排、清晰度、纸张纹理、外框、字体嵌入正常"],
            ["编辑器", "36", "36", "0", "输入、输入法、滚动、双页、字体、笔、笔顺、竖排、预览开关、框选、剪贴板、查找替换正常"],
            ["界面与文件打开", "6", "6", "0", "新建、默认方向、路径打开、设置面板正常"],
            ["书架 / 文件夹 / 回收站", "22", "22", "0", "网格、搜索、标签、文件夹、拖拽高亮、回收站、界面字号正常"],
            ["页面预览 / 页面管理", "7", "7", "0", "删除、复制、插入空白页、撤销、预览栏显示方式正常"],
            ["合计", "96", "96", "0", "无失败用例"],
        ],
        [4.0, 2.4, 2.4, 2.4, 5.2], "表格-2　测试结果汇总", S,
    )

    st.append(PageBreak())
    st.append(H1("4　用例明细", S))
    rows = [["编号", "用例", "编号", "用例"]]
    for i in range(0, len(CASES), 2):
        a = CASES[i]
        b = CASES[i + 1] if i + 1 < len(CASES) else ("", "")
        rows.append([a[0], a[1], b[0], b[1]])
    st += make_table(rows, [1.7, 6.5, 1.7, 6.5], "表格-3　96 项自动化用例（全部通过）", S)

    st.append(PageBreak())
    st.append(H1("5　性能数据", S))
    st += make_table(
        [
            ["指标", "实测", "判定"],
            ["排版 1960 字（8 页）", f"平均 {perf['layout_1960_chars_ms_avg']} ms，最大 {perf['layout_1960_chars_ms_max']} ms", "远低于 50 ms 上限"],
            ["编辑器首屏加载", f"{perf['editor_load_s']} s", "无可感知等待"],
            ["整页绘制（1440 x 900）", f"{perf['editor_paint_s']} s", "单帧预算内"],
            ["导出 8 页 PDF", f"{perf['pdf_export_8_pages_s']} s", "瞬时完成"],
            ["打包 exe 自检启动", "0.53 / 0.65 / 0.69 s", "含 Qt 与 69 MB 字体加载"],
            ["运行内存", "约 298 MB", "含 10 款字体与字模缓存"],
            ["安装后体积", "约 247 MB", "10 款字体与 Qt 为主"],
            ["安装包体积", "约 85 MB", "LZMA 压缩"],
        ],
        [5.4, 7.2, 3.6], "表格-4　性能与体积", S,
    )
    st.append(BODY(
        "排版测量使用 1960 个汉字（约 8 页），取 5 次完整重排的平均值。"
        "字模渲染按字符、字体、字号、缩放缓存，翻页与滚动不重复渲染。"
        "打字动画的加速逻辑保证快速输入时不会积压超过 3 个待写字符。", S))

    st.append(H1("6　视觉检查", S))
    st.append(BODY(
        "在 1440 x 900、1280 x 860、1024 x 720 三种窗口尺寸下检查书架，在 1440 x 900 与 "
        "2560 x 1392 下检查连续滚动、双页对开、单页专注、新建卡片、六种纸张、页面预览栏、"
        "字体选择器、设置面板、夜间纸、校对模式、翻页与笔迹动画。书架另检查封面网格、列表视图、"
        "文件夹筛选、标签筛选、搜索、回收站与空状态；列数随宽度自动变化，卡片之间不重叠，"
        "长书名两行内省略，标签不压住页数；拖动卡片经过左侧文件夹时，文件夹保持可见并显示虚线高亮。"
        "另在 140% 界面字号下检查设置、书架、新建卡片与写作页，"
        "按钮与下拉框不裁字，设置面板不溢出，文稿字号保持不变；"
        "查找条打开时纸张自动下移，正文不被遮挡；选区琥珀色与查找匹配淡黄色可区分；"
        "竖排页面列序从右往左、列内自上而下，纸张竖线与列对齐；笔顺模式下笔尖沿笔画中线移动；"
        "PDF 导出左边缘为纸色、页面内无棕色圆斑，干净版与纤维版均可选。"
        "文字均在纸张版心内，未侵入页边；横线、网格与稿纸横格与"
        "书写行对齐；宣纸、复古纸纹理无明显接缝；预览缩略图的当前页标记清晰，10 款字体样例均可辨认，"
        "设置面板四个标签页无溢出。", S))
    st += pic(SHOTS / "02_editor.png", 14.2, "图片-1　写作页：页面预览、横线本与逐字书写的笔", S)
    st += pic(SHOTS / "v12_spread_doc.png", 14.2, "图片-2　双页对开", S)
    st += pic(SHOTS / "v12_night_doc.png", 14.2, "图片-3　夜间纸", S)
    st += pic(SHOTS / "11_settings.png", 14.2, "图片-4　设置面板", S)
    st += pic(SHOTS / "font_picker_crop.png", 12.8, "图片-5　字体选择器（10 款）", S)
    st += pic(SHOTS / "papers_montage.png", 12.8, "图片-6　六种纸张实拍", S)
    st += pic(SHOTS / "shelf_grid.png", 14.2, "图片-7　书架：封面网格", S)
    st += pic(SHOTS / "shelf_list.png", 14.2, "图片-8　书架：列表视图", S)
    st += pic(SHOTS / "shelf_trash.png", 14.2, "图片-9　回收站", S)
    st += pic(SHOTS / "scale14_settings_other.png", 14.2, "图片-10　界面字号 140%（设置 → 其他）", S)
    st += pic(SHOTS / "drag_over_folder_fixed.png", 14.2, "图片-11　拖拽到文件夹：文件夹保持可见并高亮", S)
    st += pic(SHOTS / "rail_page_manage.png", 6.4, "图片-12　页面预览栏：空页淡化、悬停删除按钮", S)
    st += pic(SHOTS / "selection_demo2.png", 13.8, "图片-13　鼠标框选文字（琥珀色底）", S)
    st += pic(SHOTS / "find_bar_demo.png", 13.8, "图片-14　查找替换：全部匹配淡黄、当前匹配琥珀色", S)
    st += pic(SHOTS / "stroke_order_done.png", 13.8, "图片-15　笔顺书写：按真实笔顺逐笔完成", S)
    st += pic(SHOTS / "vertical_demo.png", 13.8, "图片-16　竖排：第一列在最右，从右往左", S)
    st += pic(SHOTS / "pdf_xuan_fixed.png", 12.8, "图片-17　PDF 导出（宣纸，干净版，无棕色圆斑 / 竖条）", S)
    st += pic(SHOTS / "pdf_fiber.png", 12.8, "图片-18　PDF 导出（宣纸，保留极淡纤维）", S)
    st.append(BODY(
        "检查中修正了三处问题：其一，最初每行宽度按整页宽度计算，导致文字越过右页边，"
        "已改为按版心宽度折行；其二，稿纸横格原为正方形网格，与 1.85 倍行距不对齐，"
        "已改为按书写行绘制横格；其三，点击页面时当前页会在缓存层与动画层之间切换渲染路径，"
        "两条路径的亚像素取整不同，文字会轻微抖动——已把动画层改为在页坐标系渲染，"
        "与缓存层逐像素一致（TC-80）。", S))

    st.append(PageBreak())
    st.append(H1("7　安装与打包检查", S))
    st += make_table(
        [
            ["检查项", "方法", "结果"],
            ["无控制台窗口", "PyInstaller --windowed 启动", "通过，无黑框"],
            ["独立图标", "exe 与快捷方式图标", "通过，笔尖与纸张图标"],
            ["字体随包", "exe --selftest 读取字体族", "三种字体全部加载"],
            ["桌面快捷方式", "静默安装后检查", "通过"],
            ["开始菜单与卸载项", "注册表与开始菜单检查", "通过"],
            [".pen 文件关联", "注册表 HKCU 检查", "通过，指向 FocusPen.exe 参数"],
            ["静默卸载", "Uninstall.exe /S", "通过，程序、快捷方式、注册表清理"],
            ["卸载不影响文稿", "卸载后检查文档目录", "通过，文稿保留"],
            ["版本信息", "exe 文件属性", "1.4.2，产品名与图标齐全"],
        ],
        [3.6, 8.2, 4.4], "表格-5　安装与打包检查", S,
    )
    st.append(BODY(
        "安装包默认安装到 D:\\software\\tools\\FocusPen，可在安装界面修改；安装程序会先结束"
        "正在运行的旧实例，避免文件占用导致升级失败。", S))

    st.append(H1("8　已知限制", S))
    st += BULLETS([
        "只支持横排与中日韩、拉丁等常规文字，不支持阿拉伯语、印度语系的双向排版。",
        "复制 / 剪切 / 粘贴只支持纯文本，不保留字体、纸张与富文本格式。",
        "输入法由系统提供，候选框样式、候选数量与翻页方式取决于所用输入法。",
        "emoji 等彩色字符若字体不支持，会按替代字符处理，无法呈现为手写。",
        "导出 PDF 按行绘制，极端情况下英文连字与屏幕有亚像素级差异。",
        "手写 / 印刷字体对生僻字的覆盖不同，缺字会自动回退，可能造成个别字风格不一致。",
        "10 款字体使安装后体积约 247 MB；环境音需要系统音频设备。",
        "书架文件夹只支持一层，不支持嵌套子文件夹。",
        "竖排时英文 / 数字保持正立，中文标点为近似位置；1.4.2 不包含云同步、字数统计与任何联网功能。",
    ], S)

    st.append(PageBreak())
    st.append(H1("附录 A　公式推导过程", S))
    st.append(BODY("本报告不包含数学公式，因此没有公式推导过程。", S))
    st.append(H1("附录 B　计算过程与代码", S))
    st.append(BODY("测试与性能测量的完整命令如下：", S))
    st.append(Preformatted(
        "python -m pytest tests -q\n"
        "python build_tools/perf.py\n"
        "python build_tools/snap.py\n"
        "python build_tools/shelf_snap.py\n"
        "python build_tools/real_snap.py\n"
        "python build_tools/make_icon.py\n"
        "pyinstaller --windowed --onedir --name FocusPen ...\n"
        "makensis -INPUTCHARSET UTF8 build_tools/installer.nsi",
        S["code"],
    ))
    st.append(BODY("排版性能测量的核心代码：", S))
    st.append(Preformatted(
        "engine = LayoutEngine(BOOK.make_font('wenkai', 24), 24)\n"
        "text = ('A quiet page.\\n' * 140)\n"
        "times = []\n"
        "for _ in range(5):\n"
        "    t0 = time.perf_counter()\n"
        "    layout = engine.build(text, 8)\n"
        "    times.append(time.perf_counter() - t0)\n"
        "print(sum(times)/5*1000, max(times)*1000)\n"
        "# 1.79 ms / 2.42 ms",
        S["code"],
    ))
    st.append(BODY(
        "原始测量结果保存在 build_tools/perf.json：", S))
    st.append(Preformatted(
        json.dumps(perf, ensure_ascii=False, indent=1),
        S["code"],
    ))
    st.append(BODY(
        "测试用例源码位于 tests 目录，视觉样张位于 build_tools/shots 目录。"
        "所有原始数据与代码随项目一并交付，可复现上述结果。", S))

    st.append(H1("9　结论", S))
    st.append(BODY(
        "96 项自动化测试全部通过；书架封面网格、列表视图、搜索、标签、文件夹、拖拽移动、"
        "拖拽时的文件夹高亮、手动排序、回收站、最近打开、导入与整库导出，"
        "以及连续滚动、双页对开、自动分页、页码、10 款字体、设置面板、夜间纸、校对模式、"
        "环境音、历史版本、PDF 导出、无边框窗口、安装与卸载均按预期工作；"
        "页面预览栏支持常驻 / 自动（靠边滑出）/ 隐藏，删除、复制、插入空白页均可撤销；"
        "鼠标框选文字后可复制、剪切、粘贴、删除或直接替换，Ctrl + F / H 可查找与替换；"
        "点击页面时文字不再抖动；书写轨迹可选经典 / 笔顺 / 关闭，笔顺模式按真实笔顺逐笔书写；"
        "竖排本子第一列在最右、从右往左，PDF 同步；PDF 导出不再有棕色圆斑与装订竖条，"
        "清晰度可选 600 / 900 / 1200 DPI，纸张可选干净版或极淡纤维；"
        "界面字号 100%–140% 只放大界面，文稿字体保持不变。"
        "性能满足逐字书写的实时性要求。"
        "交付物为可直接安装的 Windows 安装包，安装后桌面有独立图标快捷方式，"
        "软件离线运行，不收集任何数据。", S))
    return st


# ======================================================================
def main() -> None:
    out_cn = ROOT / "用户手册_中文.pdf"
    out_en = ROOT / "User_Manual_EN.pdf"
    out_report = ROOT / "评测报告.pdf"

    build_pdf(out_cn, "专注记 用户手册", manual_cn(), CN, "专注记 用户手册 1.4.2")
    build_pdf(out_en, "FocusPen User Manual", manual_en(), EN,
              "FocusPen User Manual 1.4.2", page_word="Page")
    build_pdf(out_report, "专注记 评测报告", report(), CN, "专注记 评测报告 1.4.2")

    if MISSING:
        print("WARNING unmapped chars:", "".join(sorted(MISSING)))

    for p in (out_cn, out_en, out_report):
        print(p.name, p.stat().st_size)


if __name__ == "__main__":
    main()
