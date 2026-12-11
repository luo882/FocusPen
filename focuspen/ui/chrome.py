"""悬浮标题栏、纸张选择器、提示条。"""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QIcon,
    QLinearGradient,
    QPainter,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QGraphicsOpacityEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..config import (
    FONT_CATEGORY,
    FONT_CHOICES,
    FONT_CHOICE_NAMES,
    PAPER_KEYS,
    PAPER_NAMES,
)
from .fonts import BOOK
from .icons import (
    icon_close,
    icon_export,
    icon_font,
    icon_gear,
    icon_eye,
    icon_maximize,
    icon_minimize,
    icon_paper,
    icon_rail,
    icon_restore,
    icon_shelf,
    icon_size,
    icon_swatch,
)
from .paper import PAPERS
from .theme import INK, INK_SOFT, MUTED, pxs, ui_font


class TitleLabel(QLabel):
    clicked = Signal()

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
            event.accept()
            return
        super().mousePressEvent(event)


class InlineEdit(QLineEdit):
    canceled = Signal()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.canceled.emit()
            return
        super().keyPressEvent(event)


class ChromeBar(QWidget):
    shelf_clicked = Signal()
    paper_clicked = Signal()
    export_clicked = Signal()
    size_clicked = Signal()
    font_clicked = Signal()
    rail_clicked = Signal()
    reading_clicked = Signal()
    settings_clicked = Signal()
    close_clicked = Signal()
    minimize_clicked = Signal()
    maximize_clicked = Signal()
    title_changed = Signal(str)

    HEIGHT = 46

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(self.HEIGHT)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.hide_now)

        self._effect = QGraphicsOpacityEffect(self)
        self._effect.setOpacity(1.0)
        self.setGraphicsEffect(self._effect)
        self._anim = QPropertyAnimation(self._effect, b"opacity", self)
        self._anim.setDuration(180)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.finished.connect(self._on_anim_finished)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(20, 0, 12, 0)
        lay.setSpacing(6)

        self.title_label = TitleLabel("未命名", self)
        f = ui_font(15, QFont.Weight.DemiBold)
        self.title_label.setFont(f)
        self.title_label.clicked.connect(self._start_rename)
        lay.addWidget(self.title_label)

        self.page_label = QLabel("第 1 / 1 页", self)
        pf = ui_font(12)
        self.page_label.setFont(pf)
        self.page_label.setStyleSheet(f"color: {MUTED};")
        lay.addSpacing(10)
        lay.addWidget(self.page_label)
        lay.addStretch(1)

        self.btn_rail = self._button(icon_rail(), "页面预览（Ctrl+B）")
        self.btn_font = self._button(icon_font(), "字体")
        self.btn_size = self._button(icon_size(), "字号（Ctrl+Shift+= / -）")
        self.btn_paper = self._button(icon_paper(), "换纸（Ctrl+Shift+P）")
        self.btn_export = self._button(icon_export(), "导出 PDF（Ctrl+E）")
        self.btn_shelf = self._button(icon_shelf(), "书架（Ctrl+O）")
        self.btn_read = self._button(icon_eye(), "校对模式（F2）")
        self.btn_settings = self._button(icon_gear(), "设置（Ctrl+,）")
        self.btn_rail.clicked.connect(self.rail_clicked)
        self.btn_font.clicked.connect(self.font_clicked)
        self.btn_size.clicked.connect(self.size_clicked)
        self.btn_paper.clicked.connect(self.paper_clicked)
        self.btn_export.clicked.connect(self.export_clicked)
        self.btn_shelf.clicked.connect(self.shelf_clicked)
        self.btn_read.clicked.connect(self.reading_clicked)
        self.btn_settings.clicked.connect(self.settings_clicked)
        for b in (
            self.btn_rail, self.btn_font, self.btn_size,
            self.btn_paper, self.btn_export, self.btn_shelf,
            self.btn_read, self.btn_settings,
        ):
            lay.addWidget(b)

        lay.addSpacing(8)
        self.btn_min = self._button(icon_minimize(), "最小化")
        self.btn_max = self._button(icon_maximize(), "最大化 / 还原")
        self.btn_close = self._button(icon_close(), "关闭")
        self.btn_min.clicked.connect(self.minimize_clicked)
        self.btn_max.clicked.connect(self.maximize_clicked)
        self.btn_close.clicked.connect(self.close_clicked)
        lay.addWidget(self.btn_min)
        lay.addWidget(self.btn_max)
        lay.addWidget(self.btn_close)

        self._edit = InlineEdit(self)
        self._edit.setFont(f)
        self._edit.hide()
        self._edit.returnPressed.connect(self._commit_rename)
        self._edit.editingFinished.connect(self._commit_rename)
        self._edit.canceled.connect(self._cancel_rename)

        self._title = "未命名"

    def apply_ui_scale(self) -> None:
        self.title_label.setFont(ui_font(15, QFont.Weight.DemiBold))
        self.page_label.setFont(ui_font(12))
        self._edit.setFont(ui_font(15, QFont.Weight.DemiBold))
        self.update()

    def _button(self, icon, tip: str) -> QToolButton:
        b = QToolButton(self)
        b.setIcon(icon)
        b.setIconSize(QSize(19, 19))
        b.setFixedSize(30, 30)
        b.setToolTip(tip)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        return b

    # ------------------------------------------------------------------
    def set_info(self, title: str, page: int, total: int) -> None:
        self._title = title or "未命名"
        fm = QFontMetrics(self.title_label.font())
        self.title_label.setText(fm.elidedText(self._title, Qt.TextElideMode.ElideRight, 420))
        self.page_label.setText(f"第 {page} / {total} 页")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._edit.isVisible():
            self._edit.setGeometry(self.title_label.geometry().adjusted(-3, 0, 260, 0))

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        g = QLinearGradient(0, 0, 0, self.height())
        g.setColorAt(0.0, QColor("#FBF9F2"))
        g.setColorAt(1.0, QColor("#F4F1E8"))
        p.fillRect(self.rect(), g)
        p.setPen(QPen(QColor(0, 0, 0, 22), 1))
        p.drawLine(0, self.height() - 1, self.width(), self.height() - 1)
        p.end()

    # ------------------------------------------------------------------
    def show_bar(self, animate: bool = True) -> None:
        self._hide_timer.stop()
        was_hidden = not self.isVisible()
        if was_hidden:
            self._effect.setOpacity(0.0 if animate else 1.0)
            self.show()
            self.raise_()
        if animate and was_hidden:
            self._anim.stop()
            self._anim.setStartValue(0.0)
            self._anim.setEndValue(1.0)
            self._anim.start()
        else:
            self._effect.setOpacity(1.0)

    def hide_later(self, ms: int = 1200) -> None:
        if self.isVisible():
            self._hide_timer.start(ms)

    def hide_now(self) -> None:
        if not self.isVisible():
            return
        self._anim.stop()
        self._anim.setStartValue(self._effect.opacity())
        self._anim.setEndValue(0.0)
        self._anim.start()

    def _on_anim_finished(self) -> None:
        if self._effect.opacity() <= 0.02:
            self.hide()

    def enterEvent(self, event):
        self._hide_timer.stop()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.hide_later(1000)
        super().leaveEvent(event)

    # ------------------------------------------------------------------
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            handle = self.window().windowHandle()
            if handle is not None:
                handle.startSystemMove()
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        w = self.window()
        if w.isMaximized():
            w.showNormal()
        else:
            w.showMaximized()

    # ------------------------------------------------------------------
    def _start_rename(self) -> None:
        self._edit.setText(self._title)
        self._edit.setGeometry(self.title_label.geometry().adjusted(-3, 0, 260, 0))
        self._edit.show()
        self._edit.raise_()
        self._edit.selectAll()
        self._edit.setFocus()

    def _commit_rename(self) -> None:
        if not self._edit.isVisible():
            return
        text = self._edit.text().strip()
        self._edit.hide()
        self.title_label.show()
        if text and text != self._title:
            self._title = text
            self.title_changed.emit(text)

    def _cancel_rename(self) -> None:
        self._edit.hide()
        self.title_label.show()


class PaperPicker(QWidget):
    paper_selected = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("paperPicker")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 10)
        lay.setSpacing(6)
        self._buttons: dict[str, QToolButton] = {}
        for key in PAPER_KEYS:
            spec = PAPERS[key]
            b = QToolButton(self)
            b.setCheckable(True)
            b.setAutoExclusive(True)
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            rule = None
            if spec.kind in ("ruled", "grid"):
                rule = QColor(*spec.rule[:3]).name()
            b.setIcon(icon_swatch(spec.base, rule, grid=spec.kind == "grid"))
            b.setIconSize(QSize(44, 34))
            b.setText(PAPER_NAMES.get(key, key))
            b.setFixedSize(74, 74)
            b.setFont(ui_font(11))
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self._choose(k))
            lay.addWidget(b)
            self._buttons[key] = b
        self.setFixedSize(14 * 2 + 74 * len(PAPER_KEYS) + 6 * (len(PAPER_KEYS) - 1), 96)
        self.hide()

    def apply_ui_scale(self) -> None:
        for button in self._buttons.values():
            button.setFont(ui_font(11))
        self.update()

    def _choose(self, key: str) -> None:
        self.paper_selected.emit(key)
        self.hide()

    def set_current(self, key: str) -> None:
        if key in self._buttons:
            self._buttons[key].setChecked(True)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(QPen(QColor(0, 0, 0, 28), 1))
        p.setBrush(QColor("#FAF8F1"))
        p.drawRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), 10, 10)
        p.end()


def _font_sample(key: str):
    dpr = 2
    pm = QPixmap(56 * dpr, 42 * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setFont(BOOK.make_font(key, 28))
    p.setPen(QColor(INK))
    text = "Aa" if key in ("pen", "inter") else "永"
    p.drawText(QRectF(0, 0, 56, 42), Qt.AlignmentFlag.AlignCenter, text)
    p.end()
    return QIcon(pm)


class FontPicker(QWidget):
    font_selected = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("fontPicker")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 8, 14, 10)
        outer.setSpacing(3)
        self._buttons: dict[str, QToolButton] = {}
        self._section_labels: list[QLabel] = []
        sections = (
            ("hand", "手写", 3),
            ("print", "印刷", 4),
        )
        for cat, label, cols in sections:
            lab = QLabel(label, self)
            lab.setStyleSheet(
                f"color: {MUTED}; font-size: {pxs(10)}px; padding-left: 2px;"
            )
            self._section_labels.append(lab)
            outer.addWidget(lab)
            grid = QGridLayout()
            grid.setContentsMargins(0, 0, 0, 4)
            grid.setSpacing(6)
            keys = [k for k in FONT_CHOICES if FONT_CATEGORY.get(k) == cat]
            for idx, key in enumerate(keys):
                b = QToolButton(self)
                b.setCheckable(True)
                b.setAutoExclusive(True)
                b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
                b.setIcon(_font_sample(key))
                b.setIconSize(QSize(48, 36))
                b.setText(FONT_CHOICE_NAMES.get(key, key))
                b.setFixedSize(82, 70)
                b.setFont(ui_font(10))
                b.setCursor(Qt.CursorShape.PointingHandCursor)
                b.clicked.connect(lambda _=False, k=key: self._choose(k))
                grid.addWidget(b, idx // cols, idx % cols)
                self._buttons[key] = b
            outer.addLayout(grid)
        self.setFixedSize(28 + 4 * 82 + 3 * 6, 330)
        self.hide()

    def apply_ui_scale(self) -> None:
        for label in self._section_labels:
            label.setStyleSheet(
                f"color: {MUTED}; font-size: {pxs(10)}px; padding-left: 2px;"
            )
        for button in self._buttons.values():
            button.setFont(ui_font(10))
        self.update()

    def _choose(self, key: str) -> None:
        self.font_selected.emit(key)

    def set_current(self, key: str) -> None:
        if key in self._buttons:
            self._buttons[key].setChecked(True)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(QPen(QColor(0, 0, 0, 28), 1))
        p.setBrush(QColor("#FAF8F1"))
        p.drawRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), 10, 10)
        p.end()


class Toast(QLabel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.apply_ui_scale()
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._effect = QGraphicsOpacityEffect(self)
        self._effect.setOpacity(1.0)
        self.setGraphicsEffect(self._effect)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)
        self._anim = QPropertyAnimation(self._effect, b"opacity", self)
        self._anim.setDuration(220)
        self.hide()

    def apply_ui_scale(self) -> None:
        self.setStyleSheet(
            "background: rgba(32,32,36,225); color: #F6F3EC;"
            f"border-radius: {pxs(9)}px; padding: {pxs(9)}px {pxs(18)}px;"
            f"font-size: {pxs(12)}px;"
        )

    def show_message(self, text: str, ms: int = 1700) -> None:
        self.setText(text)
        self.adjustSize()
        parent = self.parentWidget()
        if parent:
            x = (parent.width() - self.width()) // 2
            y = parent.height() - self.height() - 38
            self.move(max(8, x), max(8, y))
        self._effect.setOpacity(0.0)
        self.show()
        self.raise_()
        self._anim.stop()
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.start()
        self._timer.start(ms)
