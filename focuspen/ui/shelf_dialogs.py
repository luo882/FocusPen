"""书架用的小纸片对话框：改名、标签、确认。"""
from __future__ import annotations

import re

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .fonts import BOOK
from .theme import INK, MUTED, pxs, ui_font


class _PaperDialog(QDialog):
    def __init__(self, parent=None, width: int = 430):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setModal(True)
        self._width = pxs(width)
        self.card = QFrame(self)
        self.card.setObjectName("paperCard")
        self.card.setStyleSheet(
            """
            QFrame#paperCard {
                background: #FBF9F2;
                border: 1px solid rgba(0,0,0,0.16);
                border-radius: 14px;
            }
            """
        )
        shadow = QGraphicsDropShadowEffect(self.card)
        shadow.setBlurRadius(34)
        shadow.setOffset(0, 10)
        shadow.setColor(QColor(20, 14, 6, 90))
        self.card.setGraphicsEffect(shadow)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(26, 26, 26, 26)
        outer.addWidget(self.card)

        self.body = QVBoxLayout(self.card)
        self.body.setContentsMargins(28, 24, 28, 22)
        self.body.setSpacing(10)

        self.title_label = QLabel("", self.card)
        self.title_label.setFont(BOOK.make_font("wenkai", 24))
        self.title_label.setStyleSheet(f"color: {INK}; background: transparent;")
        self.body.addWidget(self.title_label)

        self.sub_label = QLabel("", self.card)
        self.sub_label.setWordWrap(True)
        self.sub_label.setStyleSheet(
            f"color: {MUTED}; font-size: {pxs(12)}px; background: transparent;"
        )
        self.body.addWidget(self.sub_label)

        self.body.addSpacing(4)
        self.content = QVBoxLayout()
        self.content.setSpacing(8)
        self.body.addLayout(self.content)
        self.body.addSpacing(4)

        self.button_row = QHBoxLayout()
        self.button_row.setSpacing(10)
        self.button_row.addStretch(1)
        self.body.addLayout(self.button_row)

        self.cancel_btn = QPushButton("取消", self.card)
        self.cancel_btn.clicked.connect(self.reject)
        self.ok_btn = QPushButton("确定", self.card)
        self.ok_btn.setObjectName("primary")
        self.ok_btn.clicked.connect(self.accept)
        self.button_row.addWidget(self.cancel_btn)
        self.button_row.addWidget(self.ok_btn)

    def set_texts(self, title: str, subtitle: str = "", ok: str = "确定") -> None:
        self.title_label.setText(title)
        self.sub_label.setText(subtitle)
        self.sub_label.setVisible(bool(subtitle))
        self.ok_btn.setText(ok)

    def showEvent(self, event):
        super().showEvent(event)
        self.setMinimumWidth(self._width)
        self.adjustSize()
        parent = self.parentWidget()
        if parent is not None:
            geo = parent.window().frameGeometry()
            self.move(
                geo.center().x() - self.width() // 2,
                geo.center().y() - self.height() // 2,
            )


class TextPromptDialog(_PaperDialog):
    def __init__(self, parent=None, title="", subtitle="", initial="", placeholder="", ok="确定"):
        super().__init__(parent)
        self.set_texts(title, subtitle, ok)
        self.edit = QLineEdit(self.card)
        self.edit.setFont(ui_font(15))
        self.edit.setPlaceholderText(placeholder)
        self.edit.setText(initial)
        self.edit.setStyleSheet("background: transparent; border-bottom: 1px solid rgba(60,60,60,0.28);")
        self.content.addWidget(self.edit)
        self.edit.returnPressed.connect(self.accept)
        self.edit.selectAll()

    def value(self) -> str:
        return self.edit.text().strip()

    @staticmethod
    def ask(
        parent,
        title: str,
        subtitle: str = "",
        initial: str = "",
        placeholder: str = "",
        ok: str = "确定",
    ) -> str | None:
        dlg = TextPromptDialog(parent, title, subtitle, initial, placeholder, ok)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            return dlg.value()
        return None


class TagEditorDialog(_PaperDialog):
    def __init__(self, parent=None, current: list[str] | None = None, common: list[str] | None = None):
        super().__init__(parent, width=500)
        self.set_texts("标签", "用逗号分隔；最多 8 个，每个不超过 16 字。", "保存")
        self._tags = list(dict.fromkeys(current or []))
        self._common = [t for t in (common or []) if t not in self._tags][:12]
        self._tag_buttons: list[QPushButton] = []

        self.edit = QLineEdit(self.card)
        self.edit.setFont(ui_font(14))
        self.edit.setPlaceholderText("例如：工作，周报")
        self.edit.setText("，".join(self._tags))
        self.edit.setStyleSheet("background: transparent; border-bottom: 1px solid rgba(60,60,60,0.28);")
        self.content.addWidget(self.edit)

        if self._common:
            hint = QLabel("常用", self.card)
            hint.setStyleSheet(
                f"color: {MUTED}; font-size: {pxs(11)}px; background: transparent;"
            )
            self.content.addWidget(hint)
            wrap = QWidget(self.card)
            grid = QGridLayout(wrap)
            grid.setContentsMargins(0, 0, 0, 0)
            grid.setHorizontalSpacing(6)
            grid.setVerticalSpacing(6)
            for i, tag in enumerate(self._common):
                b = QPushButton(tag, wrap)
                b.setCheckable(True)
                b.setFont(ui_font(11))
                b.setFixedHeight(pxs(28))
                b.setCursor(Qt.CursorShape.PointingHandCursor)
                b.setStyleSheet(
                    f"QPushButton {{padding: {pxs(2)}px {pxs(10)}px;"
                    f" border-radius: {pxs(5)}px;"
                    " border: 1px solid rgba(150,70,60,0.28); color: #8E4438;"
                    " background: transparent;}"
                    "QPushButton:checked {background: rgba(150,70,60,0.12);"
                    " border: 1px solid rgba(150,70,60,0.6);}"
                )
                grid.addWidget(b, i // 4, i % 4)
                self._tag_buttons.append(b)
            self.content.addWidget(wrap)

        self.edit.returnPressed.connect(self.accept)

    def tags(self) -> list[str]:
        text = self.edit.text()
        parts = [p for p in re.split(r"[，,、;；\s]+", text) if p.strip()]
        out: list[str] = []
        for part in parts:
            tag = part.strip()[:16]
            if tag and tag not in out:
                out.append(tag)
        for button in self._tag_buttons:
            tag = button.text().strip()[:16]
            if button.isChecked() and tag and tag not in out:
                out.append(tag)
        return out[:8]

    @staticmethod
    def ask(parent, current, common) -> list[str] | None:
        dlg = TagEditorDialog(parent, current, common)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            return dlg.tags()
        return None


class ConfirmDialog(_PaperDialog):
    def __init__(self, parent=None, title="", text="", ok="确定", danger=False):
        super().__init__(parent, width=430)
        self.set_texts(title, text, ok)
        if danger:
            self.ok_btn.setStyleSheet(
                "QPushButton {background: #8E3A32; color: #F8F3EA; border: none;"
                " padding: 8px 22px; border-radius: 6px; font-size: 13px;}"
                "QPushButton:hover {background: #A1483E;}"
            )
        self.cancel_btn.setFocus()

    @staticmethod
    def ask(parent, title: str, text: str, ok: str = "确定", danger: bool = False) -> bool:
        dlg = ConfirmDialog(parent, title, text, ok, danger)
        return dlg.exec() == QDialog.DialogCode.Accepted


class NoticeDialog(_PaperDialog):
    def __init__(self, parent=None, title="", text=""):
        super().__init__(parent, width=420)
        self.set_texts(title, text, "知道了")
        self.cancel_btn.hide()

    @staticmethod
    def show(parent, title: str, text: str) -> None:
        NoticeDialog(parent, title, text).exec()
