"""设置面板：页面、笔、书写、其他。"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QFont,
    QKeySequence,
    QPainter,
    QPen,
    QShortcut,
)
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QTabWidget,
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
    docs_dir,
)
from ..settings import Settings
from .fonts import BOOK
from .icons import icon_close
from .pen import draw_pen
from .theme import INK, INK_SOFT, MUTED, pxs, ui_font

# 界面字号选项：数值、显示名
UI_SCALES = (
    ("1.0", "标准（100%）"),
    ("1.15", "较大（115%）"),
    ("1.3", "大（130%）"),
    ("1.4", "特大（140%）"),
)


class PenPreview(QWidget):
    def __init__(self, settings: Settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.setFixedHeight(118)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#F2EDE2"))
        p.drawRoundedRect(QRectF(0, 0, self.width(), self.height()), 8, 8)
        p.setBrush(QColor("#EDE7DA"))
        p.drawRoundedRect(
            QRectF(self.width() / 2 - 90, 22, 180, 80), 4, 4
        )
        draw_pen(
            p,
            QPointF(self.width() / 2 - 10, 86),
            16,
            1.0,
            angle=int(self.settings.get("pen.angle", 38)),
            direction=str(self.settings.get("pen.direction", "right")),
            kind=str(self.settings.get("pen.type", "fountain")),
            night=False,
        )
        p.end()


class SettingsOverlay(QWidget):
    changed = Signal()
    reading_requested = Signal()
    writing_mode_requested = Signal(str)

    def __init__(self, settings: Settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self._loading = False
        self.current_writing_mode: str | None = None
        self._loaded_doc_mode: str | None = None
        self._row_labels: list[QLabel] = []
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self.hide()

        from .newdoc import _Card

        self.card = _Card(self)
        self._build()
        sc = QShortcut(QKeySequence("Escape"), self)
        sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        sc.activated.connect(self.hide)

    # ------------------------------------------------------------------
    def _build(self) -> None:
        outer = QVBoxLayout(self.card)
        outer.setContentsMargins(30, 22, 30, 20)
        outer.setSpacing(8)

        head = QHBoxLayout()
        title = QLabel("设置", self.card)
        f = BOOK.make_font("wenkai", 28)
        title.setFont(f)
        title.setStyleSheet(f"color: {INK};")
        head.addWidget(title)
        head.addStretch(1)
        close = QToolButton(self.card)
        close.setIcon(icon_close())
        close.setIconSize(close.iconSize())
        close.clicked.connect(self.hide)
        head.addWidget(close)
        outer.addLayout(head)

        self.tabs = QTabWidget(self.card)
        self.tabs.setDocumentMode(True)
        outer.addWidget(self.tabs, 1)

        self.tabs.addTab(self._tab_view(), "页面与视图")
        self.tabs.addTab(self._tab_pen(), "笔")
        self.tabs.addTab(self._tab_write(), "书写")
        self.tabs.addTab(self._tab_other(), "其他")

        bottom = QHBoxLayout()
        reset = QPushButton("恢复默认", self.card)
        reset.clicked.connect(self._reset)
        bottom.addWidget(reset)
        bottom.addStretch(1)
        done = QPushButton("完成", self.card)
        done.setObjectName("primary")
        done.clicked.connect(self.hide)
        bottom.addWidget(done)
        outer.addLayout(bottom)

        self.setStyleSheet(self._qss())

    def _qss(self) -> str:
        return f"""
            QTabWidget::pane {{ border: 1px solid rgba(0,0,0,0.12); border-radius: {pxs(6)}px; }}
            QTabBar::tab {{
                background: transparent; padding: {pxs(9)}px {pxs(18)}px; color: #8B857A;
                border: none; border-bottom: 2px solid transparent; font-size: {pxs(13)}px;
            }}
            QTabBar::tab:selected {{ color: #1C1C22; border-bottom: 2px solid #8A6544; }}
            QComboBox {{
                background: rgba(255,255,255,0.55); border: 1px solid rgba(0,0,0,0.14);
                border-radius: {pxs(5)}px; padding: {pxs(5)}px {pxs(9)}px;
                min-width: {pxs(150)}px; font-size: {pxs(12)}px;
            }}
            QComboBox QAbstractItemView {{
                background: #FBF9F2; selection-background-color: #E7DFD0;
                border: 1px solid rgba(0,0,0,0.14);
                font-size: {pxs(12)}px;
            }}
            QCheckBox {{ font-size: {pxs(12)}px; color: #3F3F46; spacing: {pxs(7)}px; }}
            QSlider::groove:horizontal {{
                height: {pxs(4)}px; background: #DCD5C6; border-radius: {pxs(2)}px;
            }}
            QSlider::handle:horizontal {{
                width: {pxs(14)}px; margin: -{pxs(5)}px 0; border-radius: {pxs(7)}px;
                background: #8A6544;
            }}
            """

    def apply_ui_scale(self) -> None:
        self.setStyleSheet(self._qss())
        for lab in self._row_labels:
            lab.setFixedWidth(pxs(96))
            lab.setStyleSheet(f"color: {MUTED}; font-size: {pxs(12)}px;")
        if hasattr(self, "_ui_hint"):
            self._ui_hint.setStyleSheet(f"color: {MUTED}; font-size: {pxs(11)}px;")
        self._layout_card()
        if self.card.layout() is not None:
            self.card.layout().activate()
        self.update()

    def _row(self, label: str, widget: QWidget) -> QWidget:
        w = QWidget(self.card)
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lab = QLabel(label, w)
        lab.setFixedWidth(pxs(96))
        lab.setStyleSheet(f"color: {MUTED}; font-size: {pxs(12)}px;")
        self._row_labels.append(lab)
        lay.addWidget(lab)
        lay.addWidget(widget, 1)
        return w

    def _combo(self, items: list[tuple[str, str]]) -> QComboBox:
        cb = QComboBox(self.card)
        for key, text in items:
            cb.addItem(text, key)
        cb.currentIndexChanged.connect(self._save)
        return cb

    def _check(self, text: str) -> QCheckBox:
        cb = QCheckBox(text, self.card)
        cb.toggled.connect(self._save)
        return cb

    def _page(self, title: str) -> tuple[QWidget, QVBoxLayout]:
        w = QWidget(self.card)
        lay = QVBoxLayout(w)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(10)
        return w, lay

    # ------------------------------------------------------------------
    def _tab_view(self) -> QWidget:
        w, lay = self._page("页面与视图")
        self.cb_mode = self._combo([
            ("scroll", "连续滚动"), ("spread", "双页对开"), ("single", "单页专注"),
        ])
        self.cb_fit = self._combo([("window", "适应窗口"), ("width", "适应宽度")])
        self.cb_thumb = self._combo([
            ("small", "小"), ("medium", "中"), ("large", "大"),
        ])
        self.cb_rail_side = self._combo([("left", "左侧"), ("right", "右侧")])
        self.cb_preview_mode = self._combo([
            ("auto", "自动（靠边滑出）"), ("fixed", "常驻"), ("hidden", "隐藏"),
        ])
        self.cb_writedef = self._combo([
            ("horizontal", "横排"), ("vertical", "竖排（从右往左）"),
        ])
        self.cb_docmode = self._combo([
            ("horizontal", "横排"), ("vertical", "竖排（从右往左）"),
        ])
        self.cb_export_dpi = self._combo([
            ("600", "标准 600 DPI"),
            ("900", "高清 900 DPI"),
            ("1200", "超清 1200 DPI（文件较大）"),
        ])
        self.cb_export_tex = self._combo([
            ("clean", "干净版（纯色 + 格线）"),
            ("fiber", "保留极淡纤维"),
        ])
        self.chk_export_border = self._check("导出保留页面外框线")
        self.chk_left = self._check("左手布局（预览栏在右，笔向左上）")
        self.chk_left.toggled.connect(self._left_toggled)
        self.chk_preview = self._check("显示页面预览栏")
        self.chk_numbers = self._check("显示页码")
        self.cb_pn_pos = self._combo([
            ("bottom_center", "底部居中"), ("bottom_right", "右下角"),
        ])
        self.cb_pn_fmt = self._combo([
            ("number", "1"), ("fraction", "1 / N"), ("chinese", "第 1 页"),
        ])
        lay.addWidget(self._row("视图模式", self.cb_mode))
        lay.addWidget(self._row("页面缩放", self.cb_fit))
        lay.addWidget(self._row("预览栏", self.chk_preview))
        lay.addWidget(self._row("预览栏显示", self.cb_preview_mode))
        lay.addWidget(self._row("预览栏位置", self.cb_rail_side))
        lay.addWidget(self._row("当前本子方向", self.cb_docmode))
        lay.addWidget(self._row("新建默认方向", self.cb_writedef))
        lay.addWidget(self._row("导出清晰度", self.cb_export_dpi))
        lay.addWidget(self._row("导出纸张", self.cb_export_tex))
        lay.addWidget(self.chk_export_border)
        lay.addWidget(self.chk_left)
        lay.addWidget(self._row("缩略图大小", self.cb_thumb))
        lay.addWidget(self._row("页码", self.chk_numbers))
        lay.addWidget(self._row("页码位置", self.cb_pn_pos))
        lay.addWidget(self._row("页码格式", self.cb_pn_fmt))
        lay.addStretch(1)
        return w

    def _tab_pen(self) -> QWidget:
        w, lay = self._page("笔")
        self.sl_angle = QSlider(Qt.Orientation.Horizontal, self.card)
        self.sl_angle.setRange(15, 75)
        self.sl_angle.valueChanged.connect(self._save)
        self.cb_dir = self._combo([("right", "右上（右手）"), ("left", "左上（左手）")])
        self.cb_ink = self._combo([
            ("black", "墨黑"), ("blue", "墨蓝"), ("vermilion", "朱砂"), ("graphite", "铅笔灰"),
        ])
        self.cb_pen_type = self._combo([("fountain", "钢笔"), ("pencil", "铅笔")])
        self.cb_traj = self._combo([
            ("classic", "经典（逐字显现）"),
            ("order", "笔顺（按真实笔顺）"),
            ("off", "关闭（直接落字）"),
        ])
        self.chk_rotate = self._check("笔身随笔画方向转动（笔顺模式）")
        angle_row = QWidget(self.card)
        ar = QHBoxLayout(angle_row)
        ar.setContentsMargins(0, 0, 0, 0)
        self.lb_angle = QLabel("38 度", angle_row)
        self.lb_angle.setFixedWidth(52)
        ar.addWidget(self.sl_angle, 1)
        ar.addWidget(self.lb_angle)
        self.sl_angle.valueChanged.connect(
            lambda v: self.lb_angle.setText(f"{v} 度")
        )
        self.sl_angle.valueChanged.connect(lambda _: self.preview.update())
        lay.addWidget(self._row("倾角", angle_row))
        lay.addWidget(self._row("方向", self.cb_dir))
        lay.addWidget(self._row("墨色", self.cb_ink))
        lay.addWidget(self._row("笔型", self.cb_pen_type))
        lay.addWidget(self._row("书写轨迹", self.cb_traj))
        lay.addWidget(self.chk_rotate)
        self.preview = PenPreview(self.settings, self.card)
        lay.addWidget(self.preview)
        lay.addStretch(1)
        return w

    def _tab_write(self) -> QWidget:
        w, lay = self._page("书写")
        self.cb_font = self._combo([
            (k, FONT_CHOICE_NAMES.get(k, k)) for k in FONT_CHOICES
        ])
        self.cb_size = self._combo([
            (k, FONT_SIZE_NAMES[k]) for k in ("small", "medium", "large")
        ])
        self.cb_paper = self._combo([(k, PAPER_NAMES[k]) for k in PAPER_KEYS])
        self.chk_typewriter = self._check("打字机模式（光标行保持在屏幕上方约三分之一）")
        self.chk_focus = self._check("专注模式（当前页不随书写滚动，写完最后一行再切页）")
        self.chk_night = self._check("夜间纸（深色纸面与浅色墨）")
        lay.addWidget(self._row("新建默认字体", self.cb_font))
        lay.addWidget(self._row("新建默认字号", self.cb_size))
        lay.addWidget(self._row("新建默认纸张", self.cb_paper))
        lay.addWidget(self.chk_typewriter)
        lay.addWidget(self.chk_focus)
        lay.addWidget(self.chk_night)
        lay.addStretch(1)
        return w

    def _tab_other(self) -> QWidget:
        w, lay = self._page("其他")
        self.cb_ui = self._combo(list(UI_SCALES))
        ui_hint = QLabel("只改变按钮、设置、书架等界面文字，不改文稿里的字。", self.card)
        ui_hint.setWordWrap(True)
        ui_hint.setStyleSheet(f"color: {MUTED}; font-size: {pxs(11)}px;")
        self._ui_hint = ui_hint
        lay.addWidget(self._row("界面字号", self.cb_ui))
        lay.addWidget(ui_hint)
        self.chk_backup = self._check("自动保留历史版本（.history，按小时）")
        self.chk_sound = self._check("环境音")
        self.cb_sound = self._combo([("rain", "雨声"), ("pen", "笔尖沙沙声")])
        self.sl_volume = QSlider(Qt.Orientation.Horizontal, self.card)
        self.sl_volume.setRange(0, 100)
        self.sl_volume.valueChanged.connect(self._save)
        self.lb_volume = QLabel("35%", self.card)
        self.lb_volume.setFixedWidth(48)
        self.sl_volume.valueChanged.connect(
            lambda v: self.lb_volume.setText(f"{v}%")
        )
        vol_row = QWidget(self.card)
        vr = QHBoxLayout(vol_row)
        vr.setContentsMargins(0, 0, 0, 0)
        vr.addWidget(self.sl_volume, 1)
        vr.addWidget(self.lb_volume)
        self.btn_read = QPushButton("进入校对模式（F2）", self.card)
        self.btn_read.clicked.connect(self._start_reading)
        self.btn_history = QPushButton("打开历史版本文件夹", self.card)
        self.btn_history.clicked.connect(self._open_history)
        lay.addWidget(self.chk_backup)
        lay.addWidget(self.btn_history)
        lay.addWidget(self.chk_sound)
        lay.addWidget(self._row("声音类型", self.cb_sound))
        lay.addWidget(self._row("音量", vol_row))
        lay.addWidget(self.btn_read)
        lay.addStretch(1)
        return w

    def _left_toggled(self, on: bool) -> None:
        if self._loading:
            return
        self._loading = True
        self.cb_rail_side.setCurrentIndex(
            max(0, self.cb_rail_side.findData("right" if on else "left"))
        )
        self.cb_dir.setCurrentIndex(
            max(0, self.cb_dir.findData("left" if on else "right"))
        )
        self._loading = False
        self._save()

    # ------------------------------------------------------------------
    def open(self) -> None:
        self._load()
        parent = self.parentWidget()
        if parent:
            self.setGeometry(parent.rect())
        self.show()
        self.raise_()

    def _load(self) -> None:
        self._loading = True
        s = self.settings
        self.cb_mode.setCurrentIndex(max(0, self.cb_mode.findData(s.get("view_mode", "scroll"))))
        self.cb_fit.setCurrentIndex(max(0, self.cb_fit.findData(s.get("page_fit", "window"))))
        self.cb_thumb.setCurrentIndex(max(0, self.cb_thumb.findData(s.get("thumb_size", "medium"))))
        self.cb_rail_side.setCurrentIndex(max(0, self.cb_rail_side.findData(s.get("rail_side", "left"))))
        self.chk_left.setChecked(
            str(s.get("rail_side", "left")) == "right"
            and str(s.get("pen.direction", "right")) == "left"
        )
        self.chk_preview.setChecked(bool(s.get("preview_visible", True)))
        self.cb_preview_mode.setCurrentIndex(
            max(0, self.cb_preview_mode.findData(s.get("preview_mode", "auto")))
        )
        self.cb_writedef.setCurrentIndex(
            max(
                0,
                self.cb_writedef.findData(
                    s.get("writing_default", "horizontal")
                ),
            )
        )
        self.cb_export_dpi.setCurrentIndex(
            max(0, self.cb_export_dpi.findData(str(s.get("export_dpi", 900))))
        )
        self.cb_export_tex.setCurrentIndex(
            max(0, self.cb_export_tex.findData(s.get("export_texture", "clean")))
        )
        self.chk_export_border.setChecked(bool(s.get("export_border", True)))
        mode = self.current_writing_mode
        self._loaded_doc_mode = mode
        idx = self.cb_docmode.findData(mode) if mode else -1
        if idx >= 0:
            self.cb_docmode.setCurrentIndex(idx)
        self.cb_docmode.setEnabled(mode is not None)
        self.chk_numbers.setChecked(bool(s.get("page_numbers.show", True)))
        self.cb_pn_pos.setCurrentIndex(max(0, self.cb_pn_pos.findData(s.get("page_numbers.position", "bottom_center"))))
        self.cb_pn_fmt.setCurrentIndex(max(0, self.cb_pn_fmt.findData(s.get("page_numbers.format", "number"))))
        self.sl_angle.setValue(int(s.get("pen.angle", 38)))
        self.lb_angle.setText(f"{self.sl_angle.value()} 度")
        self.cb_dir.setCurrentIndex(max(0, self.cb_dir.findData(s.get("pen.direction", "right"))))
        self.cb_ink.setCurrentIndex(max(0, self.cb_ink.findData(s.get("pen.ink", "black"))))
        self.cb_pen_type.setCurrentIndex(max(0, self.cb_pen_type.findData(s.get("pen.type", "fountain"))))
        self.cb_traj.setCurrentIndex(max(0, self.cb_traj.findData(s.get("pen_trajectory", "classic"))))
        self.chk_rotate.setChecked(bool(s.get("pen_rotate", True)))
        self.cb_font.setCurrentIndex(max(0, self.cb_font.findData(s.get("font_default", "wenkai"))))
        self.cb_size.setCurrentIndex(max(0, self.cb_size.findData(s.get("size_default", "medium"))))
        self.cb_paper.setCurrentIndex(max(0, self.cb_paper.findData(s.get("paper_default", "ruled"))))
        self.chk_typewriter.setChecked(bool(s.get("typewriter", False)))
        self.chk_focus.setChecked(bool(s.get("focus_mode", False)))
        self.chk_night.setChecked(bool(s.get("night", False)))
        scale = float(s.get("ui_scale", 1.0))
        best = min(
            range(len(UI_SCALES)),
            key=lambda i: abs(float(UI_SCALES[i][0]) - scale),
        )
        self.cb_ui.setCurrentIndex(best)
        self.chk_backup.setChecked(bool(s.get("auto_backup", True)))
        self.chk_sound.setChecked(bool(s.get("sound.enabled", False)))
        self.cb_sound.setCurrentIndex(max(0, self.cb_sound.findData(s.get("sound.kind", "rain"))))
        self.sl_volume.setValue(int(float(s.get("sound.volume", 0.35)) * 100))
        self.lb_volume.setText(f"{self.sl_volume.value()}%")
        self._loading = False
        self.preview.update()

    def _save(self) -> None:
        if self._loading:
            return
        s = self.settings
        s.set("view_mode", self.cb_mode.currentData())
        s.set("page_fit", self.cb_fit.currentData())
        s.set("thumb_size", self.cb_thumb.currentData())
        s.set("rail_side", self.cb_rail_side.currentData())
        s.set("preview_visible", self.chk_preview.isChecked())
        s.set("preview_mode", self.cb_preview_mode.currentData())
        s.set("writing_default", self.cb_writedef.currentData())
        s.set("export_dpi", int(self.cb_export_dpi.currentData() or 900))
        s.set("export_texture", self.cb_export_tex.currentData())
        s.set("export_border", self.chk_export_border.isChecked())
        if self._loaded_doc_mode:
            mode = self.cb_docmode.currentData()
            if mode and mode != self._loaded_doc_mode:
                self._loaded_doc_mode = mode
                self.writing_mode_requested.emit(mode)
        s.set("page_numbers.show", self.chk_numbers.isChecked())
        s.set("page_numbers.position", self.cb_pn_pos.currentData())
        s.set("page_numbers.format", self.cb_pn_fmt.currentData())
        s.set("pen.angle", int(self.sl_angle.value()))
        s.set("pen.direction", self.cb_dir.currentData())
        s.set("pen.ink", self.cb_ink.currentData())
        s.set("pen.type", self.cb_pen_type.currentData())
        s.set("pen_trajectory", self.cb_traj.currentData())
        s.set("pen_rotate", self.chk_rotate.isChecked())
        if self.cb_traj.currentData() == "order":
            from ..core.strokes import STROKES

            STROKES.load()
        s.set("font_default", self.cb_font.currentData())
        s.set("size_default", self.cb_size.currentData())
        s.set("paper_default", self.cb_paper.currentData())
        s.set("typewriter", self.chk_typewriter.isChecked())
        s.set("focus_mode", self.chk_focus.isChecked())
        s.set("night", self.chk_night.isChecked())
        s.set("ui_scale", float(self.cb_ui.currentData() or 1.0))
        s.set("auto_backup", self.chk_backup.isChecked())
        s.set("sound.enabled", self.chk_sound.isChecked())
        s.set("sound.kind", self.cb_sound.currentData())
        s.set("sound.volume", self.sl_volume.value() / 100.0)
        self.preview.update()
        self.changed.emit()

    def _reset(self) -> None:
        self.settings.reset()
        self._load()
        self.changed.emit()

    def _start_reading(self) -> None:
        self.hide()
        self.reading_requested.emit()

    def _open_history(self) -> None:
        from PySide6.QtCore import QUrl

        base = docs_dir()
        hist = base / ".history"
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(hist if hist.exists() else base)))

    def _layout_card(self) -> None:
        w = min(pxs(740), max(pxs(520), self.width() - 80))
        h = min(pxs(680), max(pxs(480), self.height() - 80))
        self.card.setGeometry((self.width() - w) // 2, (self.height() - h) // 2, w, h)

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
