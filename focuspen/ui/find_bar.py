"""查找替换条：一张浮在纸上的小纸片，Ctrl+F / Ctrl+H 呼出。"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QToolButton,
    QVBoxLayout,
)

from .theme import INK, MUTED, pxs, ui_font


class FindBar(QFrame):
    query_changed = Signal()
    next_requested = Signal(int)
    replace_requested = Signal()
    replace_all_requested = Signal()
    case_changed = Signal()
    closed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("findBar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._build()
        sc = QShortcut(QKeySequence("Escape"), self)
        sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        sc.activated.connect(self._close)
        self.apply_ui_scale()
        self.hide()

    # ------------------------------------------------------------------
    def _build(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(pxs(16), pxs(10), pxs(16), pxs(10))
        outer.setSpacing(pxs(6))

        row1 = QHBoxLayout()
        row1.setSpacing(pxs(6))
        self.find_edit = QLineEdit(self)
        self.find_edit.setPlaceholderText("查找…")
        self.find_edit.setFont(ui_font(13))
        self.find_edit.textChanged.connect(lambda _text: self.query_changed.emit())
        self.find_edit.returnPressed.connect(self._on_find_return)
        row1.addWidget(self.find_edit, 1)

        self.count_label = QLabel("", self)
        self.count_label.setFont(ui_font(11))
        self.count_label.setStyleSheet(f"color: {MUTED};")
        self.count_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        row1.addWidget(self.count_label)

        self.btn_prev = self._tool("↑", "上一个（Shift + Enter）")
        self.btn_next = self._tool("↓", "下一个（Enter）")
        self.btn_close = self._tool("×", "关闭（Esc）")
        self.btn_prev.clicked.connect(lambda: self.next_requested.emit(-1))
        self.btn_next.clicked.connect(lambda: self.next_requested.emit(1))
        self.btn_close.clicked.connect(self._close)
        row1.addWidget(self.btn_prev)
        row1.addWidget(self.btn_next)
        row1.addWidget(self.btn_close)
        outer.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(pxs(6))
        self.replace_edit = QLineEdit(self)
        self.replace_edit.setPlaceholderText("替换为…")
        self.replace_edit.setFont(ui_font(13))
        self.replace_edit.returnPressed.connect(
            lambda: self.replace_requested.emit()
        )
        row2.addWidget(self.replace_edit, 1)

        self.btn_replace = QPushButton("替换", self)
        self.btn_replace.setFont(ui_font(11))
        self.btn_replace.clicked.connect(lambda: self.replace_requested.emit())
        self.btn_all = QPushButton("全部替换", self)
        self.btn_all.setFont(ui_font(11))
        self.btn_all.clicked.connect(lambda: self.replace_all_requested.emit())
        self.chk_case = QCheckBox("区分大小写", self)
        self.chk_case.setFont(ui_font(11))
        self.chk_case.toggled.connect(lambda _on: self.case_changed.emit())
        row2.addWidget(self.btn_replace)
        row2.addWidget(self.btn_all)
        row2.addWidget(self.chk_case)
        outer.addLayout(row2)

    def _tool(self, text: str, tip: str) -> QToolButton:
        b = QToolButton(self)
        b.setText(text)
        b.setToolTip(tip)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setFont(ui_font(13))
        return b

    # ------------------------------------------------------------------
    def apply_ui_scale(self) -> None:
        self.setFixedWidth(pxs(520))
        lay = self.layout()
        if lay is not None:
            lay.setContentsMargins(pxs(16), pxs(10), pxs(16), pxs(10))
            lay.setSpacing(pxs(6))
        self.find_edit.setFont(ui_font(13))
        self.replace_edit.setFont(ui_font(13))
        self.count_label.setFont(ui_font(11))
        self.count_label.setFixedWidth(pxs(62))
        for b in (self.btn_prev, self.btn_next, self.btn_close):
            b.setFont(ui_font(13))
            b.setFixedSize(pxs(28), pxs(28))
        self.btn_replace.setFont(ui_font(11))
        self.btn_all.setFont(ui_font(11))
        self.chk_case.setFont(ui_font(11))
        self.setStyleSheet(
            f"""
            QFrame#findBar {{
                background: #FBF9F2;
                border: 1px solid rgba(0,0,0,0.16);
                border-radius: {pxs(10)}px;
            }}
            QFrame#findBar QLineEdit {{
                background: transparent;
                border: none;
                border-bottom: 1px solid rgba(60,60,60,0.24);
                padding: {pxs(3)}px {pxs(2)}px;
                color: {INK};
                font-size: {pxs(13)}px;
            }}
            QFrame#findBar QLineEdit:focus {{
                border-bottom: 1px solid rgba(60,60,60,0.55);
            }}
            QFrame#findBar QCheckBox {{
                color: {MUTED};
                spacing: {pxs(6)}px;
                font-size: {pxs(11)}px;
            }}
            """
        )
        self.adjustSize()

    # ------------------------------------------------------------------
    def show_find(self, replace: bool = False) -> None:
        self.adjustSize()
        self.show()
        self.raise_()
        self.focus_field(replace)

    def focus_field(self, replace: bool = False) -> None:
        if replace:
            self.replace_edit.setFocus()
            self.replace_edit.selectAll()
        else:
            self.find_edit.setFocus()
            self.find_edit.selectAll()

    def query(self) -> str:
        return self.find_edit.text()

    def replacement(self) -> str:
        return self.replace_edit.text()

    def case_sensitive(self) -> bool:
        return self.chk_case.isChecked()

    def set_query(self, text: str) -> None:
        blocked = self.find_edit.blockSignals(True)
        self.find_edit.setText(text)
        self.find_edit.blockSignals(blocked)

    def set_count(self, current: int, total: int) -> None:
        if not self.query():
            self.count_label.setText("")
        elif total <= 0:
            self.count_label.setText("无匹配")
        elif current < 0:
            self.count_label.setText(f"{total} 处")
        else:
            self.count_label.setText(f"{current + 1}/{total}")

    def _on_find_return(self) -> None:
        from PySide6.QtWidgets import QApplication

        shift = bool(QApplication.keyboardModifiers() & Qt.KeyboardModifier.ShiftModifier)
        self.next_requested.emit(-1 if shift else 1)

    def _close(self) -> None:
        self.closed.emit()
