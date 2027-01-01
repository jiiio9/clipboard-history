"""
设置窗口 — 保留天数、数量上限、主题选择、快捷键
可滚动、可缩放
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
    QSpinBox, QPushButton, QFrame, QGridLayout, QGroupBox,
    QMessageBox, QScrollArea, QWidget, QSizePolicy,
    QCheckBox, QSlider,
)

from theme_manager import THEMES


class SettingsWindow(QDialog):
    """设置对话框"""

    settings_saved = Signal(dict)
    clear_all_requested = Signal()
    theme_change_requested = Signal(str)
    glass_preview_requested = Signal(bool, int, int)  # enabled, opacity, blur

    def __init__(self, current_settings: dict, current_theme: str, db_stats: dict,
                 theme: dict, parent=None):
        super().__init__(parent)
        self._current_settings = current_settings
        self._current_theme_key = current_theme
        self._db_stats = db_stats
        self._ui_theme = theme

        self._setup_window()
        self._setup_ui()

    def _setup_window(self):
        self.setWindowTitle("⚙ 设置")
        self.setMinimumSize(420, 500)
        self.resize(440, 600)
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.WindowCloseButtonHint
            | Qt.WindowType.WindowMinMaxButtonsHint
        )

    def _setup_ui(self):
        t = self._ui_theme

        self.setStyleSheet(f"""
            QDialog {{
                background: {t["window_bg"]};
            }}
            QScrollArea {{
                background: transparent;
                border: none;
            }}
            QLabel {{
                color: {t["text_primary"]};
                background: transparent;
                border: none;
            }}
            QGroupBox {{
                color: {t["text_primary"]};
                background: transparent;
                border: 1px solid {t["border"]};
                border-radius: 10px;
                margin-top: 14px;
                padding-top: 18px;
                font-weight: bold;
            }}
            QGroupBox::title {{
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 6px;
                color: {t.get("section_label", t["primary"])};
            }}
        """)

        # ── 外层布局 ──
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)

        # ── 滚动区域 ──
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        scroll_content = QWidget()
        layout = QVBoxLayout(scroll_content)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        # ── 存储设置组 ──
        storage_group = QGroupBox("存储管理")
        storage_layout = QVBoxLayout(storage_group)
        storage_layout.setSpacing(10)

        # 保留天数
        days_layout = QHBoxLayout()
        days_layout.addWidget(QLabel("保留天数："))
        self.days_combo = QComboBox()
        self.days_combo.addItems(["1 天", "3 天", "5 天"])
        self.days_combo.setMinimumWidth(100)
        current_days = self._current_settings.get("retention_days", "3")
        days_map = {"1": 0, "3": 1, "5": 2}
        self.days_combo.setCurrentIndex(days_map.get(current_days, 1))
        days_layout.addWidget(self.days_combo)
        days_layout.addStretch()
        storage_layout.addLayout(days_layout)

        # 数量上限
        max_layout = QHBoxLayout()
        max_layout.addWidget(QLabel("数量上限："))
        self.max_spin = QSpinBox()
        self.max_spin.setRange(50, 1000)
        self.max_spin.setSingleStep(50)
        self.max_spin.setValue(int(self._current_settings.get("max_items", 200)))
        self.max_spin.setSuffix(" 条")
        self.max_spin.setMinimumWidth(100)
        max_layout.addWidget(self.max_spin)
        max_layout.addStretch()
        storage_layout.addLayout(max_layout)

        # 开机自启
        auto_layout = QHBoxLayout()
        auto_layout.addWidget(QLabel("开机自启："))
        self.auto_start_checkbox = QCheckBox()
        self.auto_start_checkbox.setChecked(
            self._current_settings.get("auto_start", "0") == "1"
        )
        auto_layout.addWidget(self.auto_start_checkbox)
        auto_layout.addStretch()
        storage_layout.addLayout(auto_layout)

        # 清空按钮
        clear_btn = QPushButton("清空所有历史记录")
        clear_btn.setObjectName("dangerBtn")
        clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        clear_btn.clicked.connect(self._on_clear_all)
        clear_btn.setMinimumHeight(36)
        storage_layout.addWidget(clear_btn)

        layout.addWidget(storage_group)

        # ── 外观设置组 ──
        appear_group = QGroupBox("外观")
        appear_layout = QVBoxLayout(appear_group)
        appear_layout.setSpacing(10)

        theme_label = QLabel("颜色主题：")
        appear_layout.addWidget(theme_label)

        # 主题网格 — 自适应列数
        theme_grid = QGridLayout()
        theme_grid.setSpacing(8)

        theme_keys = list(THEMES.keys())
        cols = 3
        for i, key in enumerate(theme_keys):
            theme_info = THEMES[key]
            row, col = divmod(i, cols)
            btn = QPushButton(theme_info["name"])
            btn.setMinimumWidth(100)
            btn.setMinimumHeight(36)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setToolTip(f"切换到{theme_info['name']}主题")
            btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            if key == self._current_theme_key:
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background: {theme_info['primary']};
                        color: white;
                        border: 2px solid {theme_info['primary']};
                        border-radius: 8px;
                        font-weight: bold;
                    }}
                """)
            else:
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background: {theme_info.get('card_bg', '#FFFFFF')};
                        color: {theme_info.get('text_primary', '#333')};
                        border: 1px solid {theme_info.get('border', '#E0E0E0')};
                        border-radius: 8px;
                    }}
                    QPushButton:hover {{
                        border-color: {theme_info['primary']};
                    }}
                """)
            btn.clicked.connect(lambda checked, k=key: self._on_theme_change(k))
            theme_grid.addWidget(btn, row, col)

        appear_layout.addLayout(theme_grid)
        layout.addWidget(appear_group)

        # ── 毛玻璃效果组 ──
        glass_group = QGroupBox("毛玻璃效果")
        glass_layout = QVBoxLayout(glass_group)
        glass_layout.setSpacing(10)

        # 开关
        glass_toggle_layout = QHBoxLayout()
        glass_toggle_layout.addWidget(QLabel("启用毛玻璃："))
        self.glass_checkbox = QCheckBox()
        glass_enabled = self._current_settings.get("glass_enabled", "0") == "1"
        self.glass_checkbox.setChecked(glass_enabled)
        self.glass_checkbox.stateChanged.connect(self._on_glass_changed)
        glass_toggle_layout.addWidget(self.glass_checkbox)
        glass_toggle_layout.addStretch()
        glass_layout.addLayout(glass_toggle_layout)

        # 透明度滑块
        opacity_layout = QHBoxLayout()
        opacity_layout.addWidget(QLabel("透明度："))
        self.glass_opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self.glass_opacity_slider.setRange(0, 100)
        self.glass_opacity_slider.setValue(
            int(self._current_settings.get("glass_opacity", "60"))
        )
        self.glass_opacity_slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        self.glass_opacity_slider.setTickInterval(10)
        self.glass_opacity_slider.valueChanged.connect(self._on_glass_changed)
        opacity_layout.addWidget(self.glass_opacity_slider, 1)
        self.glass_opacity_label = QLabel(
            f"{self.glass_opacity_slider.value()}%"
        )
        self.glass_opacity_label.setFixedWidth(36)
        opacity_layout.addWidget(self.glass_opacity_label)
        glass_layout.addLayout(opacity_layout)
        glass_layout.addWidget(QLabel("  0%=不透明，100%=全透明"))

        # 模糊程度滑块
        blur_layout = QHBoxLayout()
        blur_layout.addWidget(QLabel("模糊度："))
        self.glass_blur_slider = QSlider(Qt.Orientation.Horizontal)
        self.glass_blur_slider.setRange(0, 100)
        self.glass_blur_slider.setValue(
            int(self._current_settings.get("glass_blur", "50"))
        )
        self.glass_blur_slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        self.glass_blur_slider.setTickInterval(10)
        self.glass_blur_slider.valueChanged.connect(self._on_glass_changed)
        blur_layout.addWidget(self.glass_blur_slider, 1)
        self.glass_blur_label = QLabel(
            f"{self.glass_blur_slider.value()}%"
        )
        self.glass_blur_label.setFixedWidth(36)
        blur_layout.addWidget(self.glass_blur_label)
        glass_layout.addLayout(blur_layout)
        glass_layout.addWidget(QLabel("  0%=无叠加，100%=最重磨砂叠加"))

        # 禁用状态下滑块变灰
        if not glass_enabled:
            self.glass_opacity_slider.setEnabled(False)
            self.glass_blur_slider.setEnabled(False)

        layout.addWidget(glass_group)

        # ── 快捷键设置组 ──
        hotkey_group = QGroupBox("快捷键")
        hotkey_layout = QHBoxLayout(hotkey_group)
        hotkey_layout.setSpacing(10)
        hotkey_layout.addWidget(QLabel("呼出面板："))
        self.hotkey_label = QLabel(
            self._current_settings.get("hotkey", "Ctrl+Shift+V")
        )
        hotkey_font = QFont()
        hotkey_font.setBold(True)
        hotkey_font.setPixelSize(13)
        self.hotkey_label.setFont(hotkey_font)
        self.hotkey_label.setStyleSheet(f"""
            QLabel {{
                background: {t["card_bg"]};
                border: 2px solid {t["border"]};
                border-radius: 6px;
                padding: 4px 12px;
            }}
        """)
        hotkey_layout.addWidget(self.hotkey_label)

        change_hotkey_btn = QPushButton("修改")
        change_hotkey_btn.setObjectName("secondaryBtn")
        change_hotkey_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        change_hotkey_btn.clicked.connect(self._on_change_hotkey)
        hotkey_layout.addWidget(change_hotkey_btn)
        hotkey_layout.addStretch()
        layout.addWidget(hotkey_group)

        # ── 统计信息 ──
        stats_group = QGroupBox("数据统计")
        stats_layout = QGridLayout(stats_group)
        stats_layout.setSpacing(8)
        stats_layout.addWidget(QLabel("总记录数："), 0, 0)
        stats_layout.addWidget(QLabel(f"{self._db_stats.get('total', 0)} 条"), 0, 1)
        stats_layout.addWidget(QLabel("文字记录："), 1, 0)
        stats_layout.addWidget(QLabel(f"{self._db_stats.get('text_count', 0)} 条"), 1, 1)
        stats_layout.addWidget(QLabel("图片记录："), 2, 0)
        stats_layout.addWidget(QLabel(f"{self._db_stats.get('image_count', 0)} 条"), 2, 1)
        stats_layout.addWidget(QLabel("已置顶："), 3, 0)
        stats_layout.addWidget(QLabel(f"{self._db_stats.get('pinned', 0)} 条"), 3, 1)
        db_size = self._db_stats.get("db_size", 0)
        size_str = f"{db_size / 1024:.1f} KB" if db_size < 1024 * 1024 else f"{db_size / 1024 / 1024:.1f} MB"
        stats_layout.addWidget(QLabel("数据库大小："), 4, 0)
        stats_layout.addWidget(QLabel(size_str), 4, 1)
        layout.addWidget(stats_group)

        layout.addStretch()

        scroll.setWidget(scroll_content)
        outer_layout.addWidget(scroll, 1)

        # ── 底部按钮栏（固定在底部）──
        bottom_bar = QWidget()
        bottom_bar.setStyleSheet(f"background: {t['window_bg']}; border-top: 1px solid {t['border']};")
        bottom_layout = QHBoxLayout(bottom_bar)
        bottom_layout.setContentsMargins(20, 12, 20, 12)
        bottom_layout.addStretch()

        cancel_btn = QPushButton("取消")
        cancel_btn.setObjectName("secondaryBtn")
        cancel_btn.setMinimumHeight(34)
        cancel_btn.clicked.connect(self.reject)
        bottom_layout.addWidget(cancel_btn)

        save_btn = QPushButton("保存")
        save_btn.setMinimumHeight(34)
        save_btn.clicked.connect(self._on_save)
        bottom_layout.addWidget(save_btn)

        outer_layout.addWidget(bottom_bar)

    def _on_theme_change(self, key: str):
        self._current_theme_key = key
        self.theme_change_requested.emit(key)

    def _on_glass_changed(self):
        """玻璃效果参数变化时即时预览"""
        enabled = self.glass_checkbox.isChecked()
        opacity = self.glass_opacity_slider.value()
        blur = self.glass_blur_slider.value()

        # 更新百分比标签
        self.glass_opacity_label.setText(f"{opacity}%")
        self.glass_blur_label.setText(f"{blur}%")

        # 禁用状态下灰掉滑块
        self.glass_opacity_slider.setEnabled(enabled)
        self.glass_blur_slider.setEnabled(enabled)

        # 发送预览信号
        self.glass_preview_requested.emit(enabled, opacity, blur)

    def _on_change_hotkey(self):
        msg = QMessageBox(self)
        msg.setWindowTitle("修改快捷键")
        msg.setText(
            "快捷键修改功能将在后续版本中提供。\n\n"
            "当前默认快捷键：Ctrl+Shift+V\n\n"
            "如需自定义，请修改配置文件。"
        )
        msg.setIcon(QMessageBox.Icon.Information)
        msg.exec()

    def _on_clear_all(self):
        reply = QMessageBox.warning(
            self, "确认清空",
            "确定要清空所有剪贴板历史记录吗？\n此操作无法撤销！",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.clear_all_requested.emit()

    def _on_save(self):
        days_map = {0: "1", 1: "3", 2: "5"}
        settings = {
            "retention_days": days_map[self.days_combo.currentIndex()],
            "max_items": str(self.max_spin.value()),
            "theme": self._current_theme_key,
            "hotkey": self.hotkey_label.text(),
            "auto_start": "1" if self.auto_start_checkbox.isChecked() else "0",
            "glass_enabled": "1" if self.glass_checkbox.isChecked() else "0",
            "glass_opacity": str(self.glass_opacity_slider.value()),
            "glass_blur": str(self.glass_blur_slider.value()),
        }
        self.settings_saved.emit(settings)
        self.accept()

    def update_stats(self, stats: dict):
        self._db_stats = stats
