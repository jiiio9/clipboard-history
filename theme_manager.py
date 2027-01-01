"""
主题管理器 — 6 套预设配色方案
支持即时切换，所有组件通过信号响应主题变化
"""

from PySide6.QtCore import QObject, Signal

# ============================================================
# 主题定义：每个主题包含背景、卡片、主色调、文字色等
# ============================================================

THEMES = {
    "blue": {
        "name": "淡蓝",
        "window_bg": "#F0F5FB",
        "card_bg": "#FFFFFF",
        "card_hover": "#E3F2FD",
        "primary": "#42A5F5",
        "primary_hover": "#1E88E5",
        "primary_text": "#FFFFFF",
        "text_primary": "#212121",
        "text_secondary": "#757575",
        "text_hint": "#9E9E9E",
        "border": "#E0E0E0",
        "border_focus": "#90CAF9",
        "search_bg": "#FFFFFF",
        "danger": "#EF5350",
        "danger_hover": "#E53935",
        "pin_color": "#F9A825",
        "scrollbar_bg": "#F5F5F5",
        "scrollbar_handle": "#BDBDBD",
        "divider": "#EEEEEE",
        "status_bar_bg": "#F5F9FF",
        "section_label": "#42A5F5",
    },
    "gray": {
        "name": "浅灰",
        "window_bg": "#F5F5F5",
        "card_bg": "#FFFFFF",
        "card_hover": "#F0F0F0",
        "primary": "#757575",
        "primary_hover": "#616161",
        "primary_text": "#FFFFFF",
        "text_primary": "#212121",
        "text_secondary": "#9E9E9E",
        "text_hint": "#BDBDBD",
        "border": "#E0E0E0",
        "border_focus": "#9E9E9E",
        "search_bg": "#FFFFFF",
        "danger": "#EF5350",
        "danger_hover": "#E53935",
        "pin_color": "#F9A825",
        "scrollbar_bg": "#EEEEEE",
        "scrollbar_handle": "#BDBDBD",
        "divider": "#E8E8E8",
        "status_bar_bg": "#FAFAFA",
        "section_label": "#757575",
    },
    "orange": {
        "name": "暖橙",
        "window_bg": "#FFF6F0",
        "card_bg": "#FFFFFF",
        "card_hover": "#FFF3E0",
        "primary": "#FF7043",
        "primary_hover": "#F4511E",
        "primary_text": "#FFFFFF",
        "text_primary": "#3E2723",
        "text_secondary": "#8D6E63",
        "text_hint": "#BCAAA4",
        "border": "#FFE0B2",
        "border_focus": "#FFAB91",
        "search_bg": "#FFFFFF",
        "danger": "#EF5350",
        "danger_hover": "#E53935",
        "pin_color": "#FFA000",
        "scrollbar_bg": "#FFF3E0",
        "scrollbar_handle": "#FFCC80",
        "divider": "#FFE0B2",
        "status_bar_bg": "#FFF8F3",
        "section_label": "#FF7043",
    },
    "mint": {
        "name": "薄荷绿",
        "window_bg": "#F2FAF8",
        "card_bg": "#FFFFFF",
        "card_hover": "#E0F2F1",
        "primary": "#26A69A",
        "primary_hover": "#00897B",
        "primary_text": "#FFFFFF",
        "text_primary": "#1B5E20",
        "text_secondary": "#66BB6A",
        "text_hint": "#A5D6A7",
        "border": "#C8E6C9",
        "border_focus": "#80CBC4",
        "search_bg": "#FFFFFF",
        "danger": "#EF5350",
        "danger_hover": "#E53935",
        "pin_color": "#F9A825",
        "scrollbar_bg": "#E8F5E9",
        "scrollbar_handle": "#A5D6A7",
        "divider": "#E0F2F1",
        "status_bar_bg": "#F5FBFA",
        "section_label": "#26A69A",
    },
    "purple": {
        "name": "薰衣紫",
        "window_bg": "#F6F4FA",
        "card_bg": "#FFFFFF",
        "card_hover": "#EDE7F6",
        "primary": "#7E57C2",
        "primary_hover": "#5E35B1",
        "primary_text": "#FFFFFF",
        "text_primary": "#311B92",
        "text_secondary": "#9575CD",
        "text_hint": "#CE93D8",
        "border": "#D1C4E9",
        "border_focus": "#B39DDB",
        "search_bg": "#FFFFFF",
        "danger": "#EF5350",
        "danger_hover": "#E53935",
        "pin_color": "#F9A825",
        "scrollbar_bg": "#EDE7F6",
        "scrollbar_handle": "#CE93D8",
        "divider": "#E1BEE7",
        "status_bar_bg": "#F8F6FC",
        "section_label": "#7E57C2",
    },
    "dark": {
        "name": "暗夜",
        "window_bg": "#1A1A2E",
        "card_bg": "#252540",
        "card_hover": "#2E2E4A",
        "primary": "#89B4FA",
        "primary_hover": "#74A8F5",
        "primary_text": "#1A1A2E",
        "text_primary": "#CDD6F4",
        "text_secondary": "#A6ADC8",
        "text_hint": "#6C7086",
        "border": "#313244",
        "border_focus": "#89B4FA",
        "search_bg": "#313244",
        "danger": "#F38BA8",
        "danger_hover": "#E06C8A",
        "pin_color": "#F9E2AF",
        "scrollbar_bg": "#252540",
        "scrollbar_handle": "#585B70",
        "divider": "#313244",
        "status_bar_bg": "#1E1E30",
        "section_label": "#89B4FA",
    },
}


class ThemeManager(QObject):
    """主题管理器"""

    theme_changed = Signal(dict)  # 发射完整主题字典

    def __init__(self, theme_key: str = "blue"):
        super().__init__()
        self._current_key = theme_key if theme_key in THEMES else "blue"

    @property
    def current_theme(self) -> dict:
        return THEMES[self._current_key]

    @property
    def current_key(self) -> str:
        return self._current_key

    def set_theme(self, key: str):
        if key in THEMES and key != self._current_key:
            self._current_key = key
            self.theme_changed.emit(self.current_theme)

    def get_qss(self) -> str:
        """生成全局 QSS 样式表"""
        t = self.current_theme
        return f"""
            /* 全局样式 */
            QWidget {{
                font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
                font-size: 13px;
                color: {t["text_primary"]};
            }}

            /* 搜索框 */
            QLineEdit {{
                background: {t["search_bg"]};
                border: 2px solid {t["border"]};
                border-radius: 10px;
                padding: 8px 12px;
                font-size: 14px;
                color: {t["text_primary"]};
            }}
            QLineEdit:focus {{
                border-color: {t["border_focus"]};
            }}
            QLineEdit::placeholder {{
                color: {t["text_hint"]};
            }}

            /* 滚动条 */
            QScrollBar:vertical {{
                background: {t["scrollbar_bg"]};
                width: 8px;
                border-radius: 4px;
            }}
            QScrollBar::handle:vertical {{
                background: {t["scrollbar_handle"]};
                border-radius: 4px;
                min-height: 30px;
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0px;
            }}
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
                background: none;
            }}

            /* 按钮 */
            QPushButton {{
                border: none;
                border-radius: 6px;
                padding: 6px 16px;
                color: {t["primary_text"]};
                background: {t["primary"]};
                font-weight: bold;
            }}
            QPushButton:hover {{
                background: {t["primary_hover"]};
            }}
            QPushButton:pressed {{
                background: {t["primary_hover"]};
            }}
            QPushButton#dangerBtn {{
                background: {t["danger"]};
            }}
            QPushButton#dangerBtn:hover {{
                background: {t["danger_hover"]};
            }}
            QPushButton#secondaryBtn {{
                background: transparent;
                color: {t["text_secondary"]};
                border: 1px solid {t["border"]};
            }}
            QPushButton#secondaryBtn:hover {{
                background: {t["card_hover"]};
            }}

            /* 下拉框 */
            QComboBox {{
                background: {t["search_bg"]};
                border: 2px solid {t["border"]};
                border-radius: 6px;
                padding: 6px 12px;
                color: {t["text_primary"]};
            }}
            QComboBox:hover {{
                border-color: {t["border_focus"]};
            }}
            QComboBox::drop-down {{
                border: none;
                width: 24px;
            }}
            QComboBox QAbstractItemView {{
                background: {t["card_bg"]};
                border: 1px solid {t["border"]};
                selection-background-color: {t["card_hover"]};
                color: {t["text_primary"]};
            }}

            /* 数字输入框 */
            QSpinBox {{
                background: {t["search_bg"]};
                border: 2px solid {t["border"]};
                border-radius: 6px;
                padding: 6px 12px;
                color: {t["text_primary"]};
            }}
            QSpinBox:focus {{
                border-color: {t["border_focus"]};
            }}

            /* 标签 */
            QLabel {{
                color: {t["text_primary"]};
            }}

            /* 菜单 */
            QMenu {{
                background: {t["card_bg"]};
                border: 1px solid {t["border"]};
                border-radius: 8px;
                padding: 4px;
            }}
            QMenu::item {{
                padding: 8px 24px;
                border-radius: 4px;
            }}
            QMenu::item:selected {{
                background: {t["card_hover"]};
            }}
        """
