"""
卡片组件 — 单条剪贴板历史记录的展示卡片
支持文字预览、图片缩略图、置顶/删除操作
"""

from datetime import datetime

from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QIcon, QPixmap, QFont, QFontMetrics, QPainter, QColor
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QVBoxLayout, QLabel, QPushButton,
    QSizePolicy, QGraphicsDropShadowEffect,
)


def _elide_text(text: str, width: int, font: QFont) -> str:
    """截断文字以适应宽度"""
    fm = QFontMetrics(font)
    return fm.elidedText(text, Qt.TextElideMode.ElideRight, width)


class CardWidget(QFrame):
    """历史记录卡片"""

    clicked = Signal(int)        # 点击卡片：item_id
    pin_toggled = Signal(int)    # 切换置顶：item_id
    delete_requested = Signal(int)  # 删除：item_id

    def __init__(self, item: dict, theme: dict, parent=None):
        super().__init__(parent)
        self._item = item
        self._theme = theme
        self._hovered = False

        self.setObjectName("card")
        self.setFixedHeight(68)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setMouseTracking(True)

        self._setup_ui()
        self._apply_style()

    @property
    def item_id(self) -> int:
        return self._item["id"]

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 8, 8)
        layout.setSpacing(10)

        # ── 左侧：类型图标 ──
        self.icon_label = QLabel()
        self.icon_label.setFixedSize(44, 44)
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._set_type_icon()
        layout.addWidget(self.icon_label)

        # ── 中间：内容预览 ──
        mid_layout = QVBoxLayout()
        mid_layout.setSpacing(4)

        self.content_label = QLabel()
        self.content_label.setWordWrap(False)
        self.content_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        font = QFont()
        font.setPixelSize(14)
        self.content_label.setFont(font)
        self._set_content_preview()
        mid_layout.addWidget(self.content_label)

        # 时间标签
        self.time_label = QLabel()
        self.time_label.setObjectName("timeLabel")
        time_font = QFont()
        time_font.setPixelSize(11)
        self.time_label.setFont(time_font)
        self.time_label.setText(self._format_time(self._item["created_at"]))
        mid_layout.addWidget(self.time_label)

        layout.addLayout(mid_layout, 1)

        # ── 右侧：操作按钮 ──
        btn_layout = QVBoxLayout()
        btn_layout.setSpacing(2)

        # 置顶按钮
        self.pin_btn = QPushButton()
        self.pin_btn.setFixedSize(28, 28)
        self.pin_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.pin_btn.setToolTip("置顶" if not self._item["is_pinned"] else "取消置顶")
        self.pin_btn.clicked.connect(lambda: self.pin_toggled.emit(self.item_id))
        self._update_pin_icon()
        btn_layout.addWidget(self.pin_btn)

        # 删除按钮
        self.delete_btn = QPushButton("✕")
        self.delete_btn.setFixedSize(28, 28)
        self.delete_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.delete_btn.setToolTip("删除")
        self.delete_btn.clicked.connect(lambda: self.delete_requested.emit(self.item_id))
        btn_layout.addWidget(self.delete_btn)

        layout.addLayout(btn_layout)

        # 添加阴影
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(8)
        shadow.setOffset(0, 1)
        shadow.setColor(QColor(0, 0, 0, 20))
        self.setGraphicsEffect(shadow)

    def _set_type_icon(self):
        """设置左侧类型图标"""
        if self._item["content_type"] == "image" and self._item.get("thumbnail_blob"):
            pixmap = QPixmap()
            pixmap.loadFromData(self._item["thumbnail_blob"])
            pixmap = pixmap.scaled(42, 42, Qt.AspectRatioMode.KeepAspectRatio,
                                   Qt.TransformationMode.SmoothTransformation)
            self.icon_label.setPixmap(pixmap)
        else:
            # 文字图标：用 emoji 或字母
            self.icon_label.setText("📝")
            font = QFont()
            font.setPixelSize(22)
            self.icon_label.setFont(font)

    def _set_content_preview(self):
        """设置内容预览文字"""
        if self._item["content_type"] == "text":
            text = self._item.get("text_content", "")
            # 单行显示，截断
            elided = _elide_text(text.replace("\n", " "), 260,
                                 self.content_label.font())
            self.content_label.setText(elided)
        else:
            self.content_label.setText("🖼️ 图片")

    def _update_pin_icon(self):
        """更新置顶按钮样式"""
        if self._item["is_pinned"]:
            self.pin_btn.setText("📌")
            self.pin_btn.setStyleSheet(
                f"QPushButton {{ background: transparent; border: none; font-size: 14px; }}"
                f"QPushButton:hover {{ background: {self._theme['card_hover']}; border-radius: 4px; }}"
            )
        else:
            self.pin_btn.setText("📌")
            self.pin_btn.setStyleSheet(
                f"QPushButton {{ background: transparent; border: none; font-size: 14px; opacity: 0.4; }}"
                f"QPushButton:hover {{ background: {self._theme['card_hover']}; border-radius: 4px; }}"
            )

    def update_theme(self, theme: dict):
        self._theme = theme
        self._apply_style()
        self._update_pin_icon()

    def _apply_style(self):
        t = self._theme
        is_pinned = self._item["is_pinned"]
        border_color = t.get("pin_color", "#F9A825") if is_pinned else t["border"]

        self.setStyleSheet(f"""
            #card {{
                background: {t["card_bg"]};
                border: 1px solid {border_color};
                border-radius: 10px;
            }}
            #timeLabel {{
                color: {t["text_secondary"]};
                background: transparent;
                border: none;
            }}
            QPushButton {{
                background: transparent;
                border: none;
                color: {t["text_secondary"]};
                font-size: 13px;
            }}
            QPushButton:hover {{
                background: {t["card_hover"]};
                border-radius: 6px;
            }}
        """)

    def enterEvent(self, event):
        self._hovered = True
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.item_id)
        super().mousePressEvent(event)

    @staticmethod
    def _format_time(time_str: str) -> str:
        """格式化时间显示为相对时间"""
        try:
            dt = datetime.strptime(time_str, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            return time_str

        now = datetime.now()
        diff = now - dt

        if diff.days > 7:
            return dt.strftime("%Y-%m-%d %H:%M")
        elif diff.days > 0:
            return f"{diff.days} 天前"
        elif diff.seconds >= 3600:
            return f"{diff.seconds // 3600} 小时前"
        elif diff.seconds >= 60:
            return f"{diff.seconds // 60} 分钟前"
        else:
            return "刚刚"
