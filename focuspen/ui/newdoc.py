"""新建文档的卡片。"""
from __future__ import annotations

import datetime as _dt

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QKeySequence, QPainter, QPen, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..config import (
    FONT_CHOICES,
    FONT_CHOICE_NAMES,
    FONT_SIZE_NAMES,
    PAPER_KEYS,
    PAPER_NAMES,
)
from .fonts import BOOK
from .icons import icon_close, icon_swatch
from .paper import PAPERS
from .theme import INK, INK_SOFT, MUTED, pxs, ui_font


class NewDocOverlay(QWidget):
    create_requested = Signal(str, int, str, str, str)

    def __init__(self, parent=None, settings=None):
        super().__init__(parent)
        self.settings = settings
        self._misc_labels: list[QLabel] = []
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self.hide()

        self.card = _Card(self)
        self._build()

        sc = QShortcut(QKeySequence("Escape"), self)
        sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        sc.activated.connect(self.hide)

    # ------------------------------------------------------------------
    def _build(self) -> None:
        outer = QVBoxLayout(self.card)
        outer.setContentsMargins(42, 30, 42, 26)
        outer.setSpacing(10)

        head = QHBoxLayout()
        title = QLabel("新的一本", self.card)
        f = BOOK.make_font("wenkai", 30)
        title.setFont(f)
        title.setStyleSheet(f"color: {INK};")
        head.addWidget(title)
        head.addStretch(1)
        close = QToolButton(self.card)
        close.setIcon(icon_close())
        close.setIconSize(QSize(19, 19))
        close.setFixedSize(30, 30)
        close.clicked.connect(self.hide)
        head.addWidget(close)
        outer.addLayout(head)

        scroll = QScrollArea(self.card)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet(
            """
            QScrollArea { background: transparent; border: none; }
            QScrollArea > QWidget > QWidget { background: transparent; }
            QScrollBar:vertical {
                background: transparent; width: 10px; margin: 4px 2px;
            }
            QScrollBar::handle:vertical {
                background: rgba(90,76,56,0.28); border-radius: 5px; min-height: 28px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
                background: transparent;
            }
            """
        )
        content = QWidget()
        lay = QVBoxLayout(content)
        lay.setContentsMargins(0, 4, 8, 4)
        lay.setSpacing(12)
        scroll.setWidget(content)
        outer.addWidget(scroll, 1)
        self._scroll = scroll

        sub = QLabel("选几张纸，开始写。", self.card)
        sub.setStyleSheet(f"color: {MUTED}; font-size: {pxs(13)}px;")
        self.sub_label = sub
        lay.addWidget(sub)
        lay.addSpacing(6)

        lay.addWidget(self._label("标题"))
        self.title_edit = QLineEdit(self.card)
        self.title_edit.setFont(self._ui_font(15))
        lay.addWidget(self.title_edit)

        auto = QLabel("从 1 页开始，写满会自动续页。", self.card)
        auto.setStyleSheet(f"color: {MUTED}; font-size: {pxs(11)}px;")
        self.auto_label = auto
        lay.addWidget(auto)

        lay.addSpacing(4)
        lay.addWidget(self._label("字体"))
        font_grid = QGridLayout()
        font_grid.setHorizontalSpacing(6)
        font_grid.setVerticalSpacing(6)
        self.font_group = QButtonGroup(self)
        for i, key in enumerate(FONT_CHOICES):
            b = self._option(FONT_CHOICE_NAMES[key], self.card)
            b.setFixedWidth(108)
            self.font_group.addButton(b, i)
            font_grid.addWidget(b, i // 5, i % 5)
            if key == "wenkai":
                b.setChecked(True)
        lay.addLayout(font_grid)

        lay.addSpacing(4)
        lay.addWidget(self._label("字号"))
        size_row = QHBoxLayout()
        size_row.setSpacing(8)
        self.size_group = QButtonGroup(self)
        for i, key in enumerate(("small", "medium", "large")):
            b = self._option(FONT_SIZE_NAMES[key], self.card)
            self.size_group.addButton(b, i)
            size_row.addWidget(b)
            if key == "medium":
                b.setChecked(True)
        size_row.addStretch(1)
        lay.addLayout(size_row)

        lay.addSpacing(4)
        lay.addWidget(self._label("纸张"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)
        self.paper_group = QButtonGroup(self)
        for i, key in enumerate(PAPER_KEYS):
            spec = PAPERS[key]
            b = QPushButton(PAPER_NAMES[key], self.card)
            b.setCheckable(True)
            b.setFont(self._ui_font(11))
            rule = QColor(*spec.rule[:3]).name() if spec.kind in ("ruled", "grid") else None
            b.setIcon(icon_swatch(spec.base, rule, grid=spec.kind == "grid"))
            b.setIconSize(QSize(34, 26))
            b.setFixedHeight(pxs(56))
            b.setStyleSheet(
                "QPushButton {text-align:left; padding-left:10px;}"
            )
            self.paper_group.addButton(b, i)
            grid.addWidget(b, i // 3, i % 3)
            if key == "ruled":
                b.setChecked(True)
        lay.addLayout(grid)

        lay.addStretch(1)

        bottom = QHBoxLayout()
        hint = QLabel("Enter 创建 · Esc 取消", self.card)
        hint.setStyleSheet(f"color: {MUTED}; font-size: {pxs(12)}px;")
        self.hint_label = hint
        bottom.addWidget(hint)
        bottom.addStretch(1)
        create = QPushButton("开始写", self.card)
        create.setObjectName("primary")
        create.setCursor(Qt.CursorShape.PointingHandCursor)
        create.clicked.connect(self._create)
        bottom.addWidget(create)
        outer.addLayout(bottom)

        self.title_edit.returnPressed.connect(self._create)

        self.setStyleSheet(
            f"QLineEdit {{font-size: {pxs(15)}px; color: {INK};}}"
        )

    def _label(self, text: str) -> QLabel:
        lab = QLabel(text, self.card)
        lab.setStyleSheet(f"color: {MUTED}; font-size: {pxs(12)}px;")
        self._misc_labels.append(lab)
        return lab

    def _ui_font(self, px: int) -> QFont:
        return ui_font(px)

    def _option(self, text: str, parent) -> QPushButton:
        b = QPushButton(text, parent)
        b.setCheckable(True)
        b.setFont(self._ui_font(12))
        b.setFixedHeight(pxs(34))
        b.setMinimumWidth(54)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        return b

    # ------------------------------------------------------------------
    def apply_ui_scale(self) -> None:
        self.sub_label.setStyleSheet(f"color: {MUTED}; font-size: {pxs(13)}px;")
        self.auto_label.setStyleSheet(f"color: {MUTED}; font-size: {pxs(11)}px;")
        self.hint_label.setStyleSheet(f"color: {MUTED}; font-size: {pxs(12)}px;")
        for lab in self._misc_labels:
            lab.setStyleSheet(f"color: {MUTED}; font-size: {pxs(12)}px;")
        self.title_edit.setFont(self._ui_font(15))
        for button in list(self.font_group.buttons()) + list(self.size_group.buttons()):
            button.setFont(self._ui_font(12))
            button.setFixedHeight(pxs(34))
        for button in self.paper_group.buttons():
            button.setFont(self._ui_font(11))
            button.setFixedHeight(pxs(56))
        self.setStyleSheet(f"QLineEdit {{font-size: {pxs(15)}px; color: {INK};}}")
        self._layout_card()
        if self.card.layout() is not None:
            self.card.layout().activate()
        if hasattr(self, "_scroll"):
            self._scroll.widget().updateGeometry()
            self._scroll.updateGeometry()

    def _layout_card(self) -> None:
        w = min(pxs(700), max(pxs(480), self.width() - 80))
        h = min(pxs(680), max(pxs(440), self.height() - 80))
        self.card.setGeometry(
            (self.width() - w) // 2, (self.height() - h) // 2, w, h
        )

    def open(self) -> None:
        self.apply_ui_scale()
        today = _dt.date.today()
        self.title_edit.setText(f"未命名 · {today.month}月{today.day}日")
        fkey = str(self.settings.get("font_default", "wenkai")) if self.settings else "wenkai"
        skey = str(self.settings.get("size_default", "medium")) if self.settings else "medium"
        pkey = str(self.settings.get("paper_default", "ruled")) if self.settings else "ruled"
        fidx = FONT_CHOICES.index(fkey) if fkey in FONT_CHOICES else 0
        sidx = ("small", "medium", "large").index(skey) if skey in ("small", "medium", "large") else 1
        pidx = PAPER_KEYS.index(pkey) if pkey in PAPER_KEYS else 0
        for i, b in enumerate(self.font_group.buttons()):
            b.setChecked(self.font_group.id(b) == fidx)
        for b in self.size_group.buttons():
            b.setChecked(self.size_group.id(b) == sidx)
        for b in self.paper_group.buttons():
            b.setChecked(self.paper_group.id(b) == pidx)
        self.show()
        self.raise_()
        self.title_edit.setFocus()
        self.title_edit.selectAll()

    def _create(self) -> None:
        title = self.title_edit.text().strip() or "未命名"
        pages = 1
        fid = self.font_group.checkedId()
        sid = self.size_group.checkedId()
        bid = self.paper_group.checkedId()
        font = FONT_CHOICES[fid] if 0 <= fid < len(FONT_CHOICES) else "wenkai"
        size = ("small", "medium", "large")[sid] if 0 <= sid < 3 else "medium"
        paper = PAPER_KEYS[bid] if 0 <= bid < len(PAPER_KEYS) else "ruled"
        self.hide()
        self.create_requested.emit(title, int(pages), paper, font, size)

    # ------------------------------------------------------------------
    def resizeEvent(self, event):
        self._layout_card()
        super().resizeEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.fillRect(self.rect(), QColor(28, 24, 18, 120))
        r = self.card.geometry()
        for spread, alpha in ((18, 16), (8, 26), (2, 40)):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, alpha))
            p.drawRoundedRect(
                QRectF(r).adjusted(-spread, -spread + 8, spread, spread + 8), 16, 16
            )
        p.end()


class _Card(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(QPen(QColor(0, 0, 0, 26), 1))
        p.setBrush(QColor("#FBF9F2"))
        p.drawRoundedRect(
            QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), 14, 14
        )
        p.end()
