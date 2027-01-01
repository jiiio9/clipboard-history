"""
主窗口 — 剪贴板历史面板
显示所有记录卡片，支持搜索、排序，可拖动、可原生缩放
"""

import ctypes
import ctypes.wintypes

import shiboken6

from PySide6.QtCore import Qt, Signal, QTimer, QPoint, QEvent, QObject
from PySide6.QtGui import (
    QFont, QKeySequence, QShortcut, QColor, QMouseEvent,
)
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLineEdit, QScrollArea, QLabel, QPushButton,
    QApplication, QSizePolicy,
    QFrame,
)

from card_widget import CardWidget

WM_NCHITTEST = 0x0084
BORDER = 5


class TitleBar(QWidget):
    """自定义标题栏，支持拖动"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._dragging = False
        self._drag_start = QPoint()
        self.setFixedHeight(36)
        self.setCursor(Qt.CursorShape.ArrowCursor)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 4, 8, 4)
        layout.setSpacing(8)

        title_label = QLabel("📋 剪贴板历史")
        title_font = QFont()
        title_font.setPixelSize(16)
        title_font.setBold(True)
        title_label.setFont(title_font)
        title_label.setObjectName("titleLabel")
        layout.addWidget(title_label)
        layout.addStretch()

        settings_btn = QPushButton("⚙")
        settings_btn.setFixedSize(32, 32)
        settings_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        settings_btn.setToolTip("设置")
        settings_btn.setObjectName("settingsBtn")
        layout.addWidget(settings_btn)

        close_btn = QPushButton("✕")
        close_btn.setFixedSize(32, 32)
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setToolTip("关闭面板")
        close_btn.setObjectName("closeBtn")
        layout.addWidget(close_btn)

        self.settings_btn = settings_btn
        self.close_btn = close_btn

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._drag_start = event.globalPosition().toPoint()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._dragging:
            delta = event.globalPosition().toPoint() - self._drag_start
            window = self.window()
            if window:
                window.move(window.pos() + delta)
            self._drag_start = event.globalPosition().toPoint()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        self._dragging = False
        super().mouseReleaseEvent(event)


class MainWindow(QMainWindow):
    """剪贴板历史主面板"""

    item_copy_requested = Signal(int)
    pin_toggle_requested = Signal(int)
    delete_requested = Signal(int)
    search_changed = Signal(str)
    settings_requested = Signal()
    panel_closing = Signal()

    def __init__(self, theme: dict, parent=None):
        super().__init__(parent)
        self._theme = theme
        self._all_items: list[dict] = []
        self._search_text = ""
        self._glass_enabled = False
        self._glass_opacity = 60
        self._glass_blur = 50

        self._setup_window()
        self._setup_ui()
        self._apply_theme()

    def _setup_window(self):
        self.setWindowTitle("剪贴板历史")
        self.setMinimumSize(100, 120)
        self.resize(440, 580)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Window
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        QShortcut(QKeySequence("Escape"), self, self.hide)

    def _setup_ui(self):
        outer = QWidget(self)
        outer.setObjectName("outerContainer")
        self.setCentralWidget(outer)

        layout = QVBoxLayout(outer)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        container = QWidget()
        container.setObjectName("mainContainer")
        container_layout = QVBoxLayout(container)
        container_layout.setContentsMargins(0, 0, 0, 10)
        container_layout.setSpacing(0)

        self.title_bar = TitleBar()
        self.title_bar.settings_btn.clicked.connect(self.settings_requested.emit)
        self.title_bar.close_btn.clicked.connect(self.hide)
        container_layout.addWidget(self.title_bar)

        search_wrapper = QWidget()
        search_wrapper.setObjectName("searchWrapper")
        search_layout = QHBoxLayout(search_wrapper)
        search_layout.setContentsMargins(12, 4, 12, 8)
        search_layout.setSpacing(0)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("🔍  搜索剪贴板内容...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.setMinimumHeight(34)
        self.search_input.textChanged.connect(self._on_search)
        search_layout.addWidget(self.search_input)
        container_layout.addWidget(search_wrapper)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll_area.setObjectName("scrollArea")
        self.scroll_area.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        self.card_container = QWidget()
        self.card_container.setObjectName("cardContainer")
        self.card_layout = QVBoxLayout(self.card_container)
        self.card_layout.setContentsMargins(12, 0, 12, 0)
        self.card_layout.setSpacing(6)
        self.card_layout.addStretch()

        self.scroll_area.setWidget(self.card_container)
        container_layout.addWidget(self.scroll_area, 1)

        self.status_label = QLabel()
        self.status_label.setObjectName("statusLabel")
        status_font = QFont()
        status_font.setPixelSize(11)
        self.status_label.setFont(status_font)
        self.status_label.setContentsMargins(16, 4, 16, 4)
        container_layout.addWidget(self.status_label)

        layout.addWidget(container)

    # ================================================================
    #  原生缩放：WM_NCHITTEST + DPI 修正
    # ================================================================

    def nativeEvent(self, eventType, message):
        """通过 WM_NCHITTEST 实现无边框窗口的原生边缘缩放"""
        if eventType == "windows_generic_MSG":
            msg = ctypes.wintypes.MSG.from_address(int(message))
            if msg.message == WM_NCHITTEST:
                # 提取物理像素坐标
                x_phys = ctypes.c_short(msg.lParam & 0xFFFF).value
                y_phys = ctypes.c_short((msg.lParam >> 16) & 0xFFFF).value

                # DPI 缩放转换：物理像素 → 逻辑像素
                screen = self.screen()
                ratio = screen.devicePixelRatio() if screen else 1.0
                x = int(x_phys / ratio)
                y = int(y_phys / ratio)

                # 窗口在屏幕上的逻辑矩形
                geo = self.frameGeometry()
                left = geo.left()
                right = geo.right()
                top = geo.top()
                bottom = geo.bottom()

                # 标题栏区域（BORDER ~ 36px）让 TitleBar 处理拖动，不触发边缘缩放
                title_bar_zone = (top + BORDER <= y <= top + 36)
                if title_bar_zone and y < bottom - BORDER:
                    return False, 0  # 交给 Qt 客户区处理

                on_left = x < left + BORDER
                on_right = x > right - BORDER
                on_top = y < top + BORDER
                on_bottom = y > bottom - BORDER

                if on_top and on_left:
                    return True, 13   # HTTOPLEFT
                if on_top and on_right:
                    return True, 14   # HTTOPRIGHT
                if on_bottom and on_left:
                    return True, 16   # HTBOTTOMLEFT
                if on_bottom and on_right:
                    return True, 17   # HTBOTTOMRIGHT
                if on_top:
                    return True, 12   # HTTOP
                if on_bottom:
                    return True, 15   # HTBOTTOM
                if on_left:
                    return True, 10   # HTLEFT
                if on_right:
                    return True, 11   # HTRIGHT

        return False, 0

    # ================================================================
    #  业务方法
    # ================================================================

    def _on_search(self, text: str):
        self._search_text = text
        self.search_changed.emit(text)

    def set_items(self, items: list[dict], search_query: str = ""):
        self._all_items = items
        self._search_text = search_query

        # 即时清除旧卡片（不用 deleteLater，避免和新卡片冲突）
        while self.card_layout.count():
            layout_item = self.card_layout.takeAt(0)
            w = layout_item.widget()
            if w:
                w.hide()
                w.setParent(None)
                shiboken6.delete(w)

        pinned_items = [it for it in items if it["is_pinned"]]
        normal_items = [it for it in items if not it["is_pinned"]]

        def add_section_label(text: str):
            label = QLabel(text)
            label.setObjectName("sectionLabel")
            font = QFont()
            font.setPixelSize(12)
            font.setBold(True)
            label.setFont(font)
            self.card_layout.addWidget(label)

        if pinned_items:
            add_section_label(f"📌 已置顶 ({len(pinned_items)})")
            for item in pinned_items:
                self.card_layout.addWidget(self._create_card(item))

        if normal_items:
            if pinned_items:
                sep = QFrame()
                sep.setFrameShape(QFrame.Shape.HLine)
                sep.setObjectName("divider")
                self.card_layout.addWidget(sep)
            add_section_label(f"📋 最近记录 ({len(normal_items)})")
            for item in normal_items:
                self.card_layout.addWidget(self._create_card(item))

        if not items:
            empty_label = QLabel("暂无剪贴板记录")
            empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty_label.setObjectName("emptyLabel")
            empty_font = QFont()
            empty_font.setPixelSize(14)
            empty_label.setFont(empty_font)
            self.card_layout.addWidget(empty_label)

        self.card_layout.addStretch()
        self._update_status()
        # 强制重绘
        self.card_container.updateGeometry()
        self.card_container.update()
        self.scroll_area.updateGeometry()

    def _create_card(self, item: dict) -> CardWidget:
        card = CardWidget(item, self._theme)
        card.clicked.connect(self.item_copy_requested.emit)
        card.pin_toggled.connect(self.pin_toggle_requested.emit)
        card.delete_requested.connect(self.delete_requested.emit)
        return card

    def _update_status(self):
        total = len(self._all_items)
        pinned = sum(1 for it in self._all_items if it["is_pinned"])
        text = f"共 {total} 条记录"
        if pinned:
            text += f"  ·  {pinned} 条置顶"
        if self._search_text:
            text += f"  ·  搜索: \"{self._search_text}\""
        self.status_label.setText(text)

    def show_copy_feedback(self):
        """显示复制成功提示"""
        old = self.status_label.text()
        self.status_label.setText("✅ 已复制到剪贴板")
        self.status_label.setStyleSheet(
            f"color: {self._theme.get('primary', '#42A5F5')}; "
            "background: transparent; border: none; font-weight: bold;"
        )
        QTimer.singleShot(1500, lambda: (
            self.status_label.setText(old),
            self._apply_theme(),
        ))

    def set_glass_params(self, enabled: bool, opacity: int, blur: int):
        """设置毛玻璃参数并刷新样式"""
        self._glass_enabled = enabled
        self._glass_opacity = opacity
        self._glass_blur = blur
        self._apply_theme()

    def update_theme(self, theme: dict):
        self._theme = theme
        self._apply_theme()
        for i in range(self.card_layout.count()):
            widget = self.card_layout.itemAt(i).widget()
            if isinstance(widget, CardWidget):
                widget.update_theme(theme)

    @staticmethod
    def _hex_to_rgba(hex_color: str, alpha: int) -> str:
        """#RRGGBB → rgba(r, g, b, a)"""
        h = hex_color.lstrip("#")
        return f"rgba({int(h[0:2],16)}, {int(h[2:4],16)}, {int(h[4:6],16)}, {alpha})"

    def _apply_theme(self):
        t = self._theme

        # 毛玻璃模式下使用半透明背景
        # 透明度 0=不透明(alpha=255) → 100=全透明(alpha=0)
        if self._glass_enabled:
            alpha = int((100 - self._glass_opacity) * 2.55)
            alpha = max(0, min(255, alpha))
            bg = self._hex_to_rgba(t["window_bg"], alpha)
        else:
            bg = t["window_bg"]

        self.setStyleSheet(f"""
            #outerContainer {{
                background: transparent;
            }}
            #mainContainer {{
                background: {bg};
                border: 1px solid {t["border"]};
            }}
            #scrollArea {{
                background: transparent;
                border: none;
            }}
            #cardContainer {{
                background: transparent;
            }}
            TitleBar {{
                background: transparent;
                border: none;
            }}
            #searchWrapper {{
                background: transparent;
            }}
            #titleLabel {{
                color: {t["text_primary"]};
                background: transparent;
                border: none;
            }}
            #statusLabel {{
                color: {t["text_secondary"]};
                background: transparent;
                border: none;
            }}
            #sectionLabel {{
                color: {t.get("section_label", t["primary"])};
                background: transparent;
                border: none;
                padding: 4px 0px;
            }}
            #emptyLabel {{
                color: {t["text_hint"]};
                background: transparent;
                border: none;
                padding: 40px 0px;
            }}
            #settingsBtn {{
                background: transparent;
                border: none;
                font-size: 16px;
            }}
            #settingsBtn:hover {{
                background: {t["card_hover"]};
                border-radius: 6px;
            }}
            #closeBtn {{
                background: transparent;
                border: none;
                font-size: 16px;
                color: {t["text_secondary"]};
            }}
            #closeBtn:hover {{
                background: #EF5350;
                color: white;
                border-radius: 6px;
            }}
            #divider {{
                background: {t["divider"]};
                border: none;
                max-height: 1px;
            }}
        """)

    def closeEvent(self, event):
        event.ignore()
        self.hide()

    def showEvent(self, event):
        super().showEvent(event)
        self.search_input.setFocus()
        self.search_input.selectAll()

    def hideEvent(self, event):
        super().hideEvent(event)
        self.panel_closing.emit()

    def focusOutEvent(self, event):
        QTimer.singleShot(150, self._check_focus)
        super().focusOutEvent(event)

    def _check_focus(self):
        if ctypes.windll.user32.GetAsyncKeyState(0x01) & 0x8000:
            return
        if not self.isActiveWindow() and self.isVisible():
            self.hide()
