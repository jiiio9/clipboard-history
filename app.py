"""
应用主控 — 协调所有子系统
系统托盘、全局快捷键、剪贴板监听、窗口管理
"""

import ctypes
import ctypes.wintypes
import os
import sys
import json
import subprocess

from PySide6.QtCore import Qt, QTimer, Signal, QObject
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor, QAction, QFont
from PySide6.QtWidgets import (
    QApplication, QSystemTrayIcon, QMenu, QMessageBox,
)

from database import Database, DB_PATH
from clipboard_monitor import ClipboardMonitor
from glass_effect import apply_glass, remove_glass
from theme_manager import ThemeManager
from main_window import MainWindow
from settings_window import SettingsWindow


# ============================================================
# Windows 全局快捷键（通过 RegisterHotKey API）
# ============================================================

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008

VK_CODES = {
    "A": 0x41, "B": 0x42, "C": 0x43, "D": 0x44, "E": 0x45, "F": 0x46, "G": 0x47,
    "H": 0x48, "I": 0x49, "J": 0x4A, "K": 0x4B, "L": 0x4C, "M": 0x4D, "N": 0x4E,
    "O": 0x4F, "P": 0x50, "Q": 0x51, "R": 0x52, "S": 0x53, "T": 0x54, "U": 0x55,
    "V": 0x56, "W": 0x57, "X": 0x58, "Y": 0x59, "Z": 0x5A,
    "0": 0x30, "1": 0x31, "2": 0x32, "3": 0x33, "4": 0x34,
    "5": 0x35, "6": 0x36, "7": 0x37, "8": 0x38, "9": 0x39,
    "F1": 0x70, "F2": 0x71, "F3": 0x72, "F4": 0x73, "F5": 0x74,
    "F6": 0x75, "F7": 0x76, "F8": 0x77, "F9": 0x78, "F10": 0x79,
    "F11": 0x7A, "F12": 0x7B,
}

WM_HOTKEY = 0x0312
HOTKEY_ID = 1


def parse_hotkey(hotkey_str: str) -> tuple:
    """解析快捷键字符串 'Ctrl+Shift+V' → (modifiers, vk_code)"""
    parts = [p.strip() for p in hotkey_str.split("+")]
    mod = 0
    vk = None
    for p in parts:
        p_lower = p.lower()
        if p_lower == "ctrl" or p_lower == "control":
            mod |= MOD_CONTROL
        elif p_lower == "shift":
            mod |= MOD_SHIFT
        elif p_lower == "alt":
            mod |= MOD_ALT
        elif p_lower == "win" or p_lower == "windows":
            mod |= MOD_WIN
        else:
            # 尝试匹配键码
            upper = p.upper()
            if upper in VK_CODES:
                vk = VK_CODES[upper]
            elif len(p) == 1:
                vk = ord(upper)
    if vk is None:
        # 默认 V
        vk = 0x56
    return mod, vk


# ============================================================
# 应用图标生成
# ============================================================

def create_app_icon(size: int = 64) -> QIcon:
    """程序化生成蓝色剪贴板图标"""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    # 背景圆角矩形
    margin = 4
    painter.setBrush(QColor("#42A5F5"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(margin, margin, size - 2 * margin,
                            size - 2 * margin, size // 5, size // 5)

    # 内部剪贴板图案（简化的横线和竖线）
    painter.setBrush(QColor("#FFFFFF"))
    # 顶部横线
    line_y = size * 0.25
    painter.drawRoundedRect(int(size * 0.22), int(line_y),
                            int(size * 0.56), int(size * 0.06), 2, 2)
    # 中间几条横线
    for i in range(3):
        ly = size * 0.40 + i * size * 0.12
        painter.setOpacity(0.9 - i * 0.25)
        painter.drawRoundedRect(int(size * 0.22), int(ly),
                                int(size * 0.56), int(size * 0.06), 2, 2)

    painter.setOpacity(1.0)
    # 右侧竖条（剪贴板夹）
    painter.setBrush(QColor("#1976D2"))
    painter.drawRoundedRect(int(size * 0.78), int(size * 0.18),
                            int(size * 0.08), int(size * 0.30), 3, 3)

    painter.end()
    return QIcon(pixmap)


# ============================================================
# 开机自启管理
# ============================================================

def _startup_path() -> str:
    """获取启动文件夹中快捷方式的路径"""
    startup_dir = os.path.join(
        os.environ.get("APPDATA", ""),
        "Microsoft", "Windows", "Start Menu", "Programs", "Startup"
    )
    return os.path.join(startup_dir, "ClipboardHistory.lnk")


def set_auto_start(enabled: bool):
    """启用/禁用开机自启"""
    shortcut = _startup_path()
    if enabled:
        # 用 PowerShell 创建快捷方式
        exe = sys.executable
        work_dir = os.path.dirname(exe)
        ps = f'''
$ws = New-Object -ComObject WScript.Shell
$sc = $ws.CreateShortcut("{shortcut}")
$sc.TargetPath = "{exe}"
$sc.WorkingDirectory = "{work_dir}"
$sc.Description = "剪贴板历史管理器"
$sc.WindowStyle = 7
$sc.Save()
'''
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps],
            capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW
        )
    else:
        try:
            os.remove(shortcut)
        except FileNotFoundError:
            pass


def is_auto_start() -> bool:
    """检查是否已启用开机自启"""
    return os.path.exists(_startup_path())


# ============================================================
# App 主类
# ============================================================

class App(QObject):
    """应用主控制器"""

    def __init__(self):
        super().__init__()
        self.db = Database()
        self.theme_manager = ThemeManager()
        self.monitor = ClipboardMonitor()

        # 初始化主题
        saved_theme = self.db.get_setting("theme", "blue")
        self.theme_manager.set_theme(saved_theme)

        # 创建主窗口
        self.main_window = MainWindow(self.theme_manager.current_theme)
        self.main_window.hide()

        # 设置窗口（延迟创建）
        self.settings_window: SettingsWindow | None = None

        # 系统托盘
        self.tray_icon: QSystemTrayIcon | None = None
        self._setup_tray()

        # 清理定时器（每 10 分钟）
        self.cleanup_timer = QTimer(self)
        self.cleanup_timer.timeout.connect(self._run_cleanup)
        self.cleanup_timer.start(10 * 60 * 1000)

        # 连接信号
        self._connect_signals()

        # 启动监听
        self.monitor.start()

        # 启动时清理一次
        self._run_cleanup()

        # 同步开机自启状态
        self._sync_auto_start()

        # 启动时应用毛玻璃效果
        self._apply_glass_to_all()

    def _setup_tray(self):
        """初始化系统托盘"""
        self.tray_icon = QSystemTrayIcon(self)
        self.tray_icon.setIcon(create_app_icon())
        self.tray_icon.setToolTip("剪贴板历史管理器")

        # 右键菜单
        menu = QMenu()

        show_action = QAction("📋 打开面板", menu)
        show_action.triggered.connect(self.toggle_panel)
        menu.addAction(show_action)

        menu.addSeparator()

        settings_action = QAction("⚙ 设置", menu)
        settings_action.triggered.connect(self.show_settings)
        menu.addAction(settings_action)

        menu.addSeparator()

        exit_action = QAction("🚪 退出", menu)
        exit_action.triggered.connect(self.quit_app)
        menu.addAction(exit_action)

        self.tray_icon.setContextMenu(menu)

        # 左键点击打开面板
        self.tray_icon.activated.connect(self._on_tray_activated)

        self.tray_icon.show()

        # 首次运行提示
        first_run = self.db.get_setting("first_run", "1")
        if first_run == "1":
            self.tray_icon.showMessage(
                "剪贴板历史管理器",
                "已开始在后台记录剪贴板内容。\n"
                "按 Ctrl+Shift+V 打开历史面板\n"
                "右键托盘图标查看更多选项",
                QSystemTrayIcon.MessageIcon.Information,
                5000,
            )
            self.db.set_setting("first_run", "0")

    def _on_tray_activated(self, reason):
        """托盘图标交互"""
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.toggle_panel()

    def _connect_signals(self):
        """连接所有信号"""
        # 剪贴板监听
        self.monitor.new_item.connect(self._on_new_item)

        # 主窗口
        self.main_window.item_copy_requested.connect(self._on_copy_item)
        self.main_window.pin_toggle_requested.connect(self._on_toggle_pin)
        self.main_window.delete_requested.connect(self._on_delete_item)
        self.main_window.search_changed.connect(self._on_search)
        self.main_window.settings_requested.connect(self.show_settings)
        self.main_window.panel_closing.connect(self._on_panel_closing)

        # 主题变化
        self.theme_manager.theme_changed.connect(self._on_theme_changed)

    # ================================================================
    # 全局快捷键（通过 nativeEvent 处理 WM_HOTKEY）
    # ================================================================

    def register_hotkey(self):
        """注册全局快捷键"""
        hotkey_str = self.db.get_setting("hotkey", "Ctrl+Shift+V")
        mod, vk = parse_hotkey(hotkey_str)
        # 先取消之前的注册
        ctypes.windll.user32.UnregisterHotKey(None, HOTKEY_ID)
        result = ctypes.windll.user32.RegisterHotKey(None, HOTKEY_ID, mod, vk)
        if result == 0:
            print(f"警告：全局快捷键注册失败 ({hotkey_str})")
            if self.tray_icon:
                self.tray_icon.showMessage(
                    "快捷键冲突",
                    f"全局快捷键 {hotkey_str} 注册失败。\n"
                    "可能被其他软件占用（如 PowerToys、Ditto 等）。\n"
                    "你仍可通过托盘图标打开面板。",
                    QSystemTrayIcon.MessageIcon.Warning,
                    8000,
                )

    def handle_hotkey(self):
        """处理 WM_HOTKEY 消息"""
        self.toggle_panel()

    # ================================================================
    # 业务逻辑
    # ================================================================

    def _on_new_item(self, data: dict):
        """新剪贴板内容到达 — 同样内容只更新时间戳，提到顶部"""
        content_hash = data.get("content_hash", "")
        if content_hash:
            existing = self.db.find_by_hash(content_hash)
            if existing:
                # 已存在：更新 created_at（提到顶部），不新增
                self.db.bump_item(existing["id"])
                if self.main_window.isVisible():
                    self._refresh_panel(self.main_window._search_text)
                return

        self.db.add_item(
            content_type=data["content_type"],
            text_content=data.get("text_content"),
            image_blob=data.get("image_blob"),
            image_format=data.get("image_format"),
            thumbnail_blob=data.get("thumbnail_blob"),
            char_count=data.get("char_count", 0),
            content_hash=content_hash,
        )

        # 如果面板打开着，自动刷新
        if self.main_window.isVisible():
            self._refresh_panel(self.main_window._search_text)

    def toggle_panel(self):
        """切换面板显示"""
        if self.main_window.isVisible():
            self.main_window.hide()
        else:
            self._refresh_panel()
            self.main_window.show()
            self.main_window.raise_()
            self.main_window.activateWindow()

    def _refresh_panel(self, search_query: str = ""):
        """刷新面板内容"""
        items = self.db.get_items(search_query=search_query)
        self.main_window.set_items(items, search_query=search_query)

    def _on_panel_closing(self):
        """面板关闭后恢复监听"""
        self.monitor.resume()

    def _on_copy_item(self, item_id: int):
        """复制记录到剪贴板"""
        item = self.db.get_item_by_id(item_id)
        if not item:
            return
        self.monitor.pause()
        ClipboardMonitor.copy_to_clipboard(item)
        self.db.touch_item(item_id)
        self.monitor.resume()
        # 不关闭窗口，显示已复制提示
        self.main_window.show_copy_feedback()

    def _on_toggle_pin(self, item_id: int):
        """切换置顶"""
        self.db.toggle_pin(item_id)
        self._refresh_panel(self.main_window._search_text)

    def _on_delete_item(self, item_id: int):
        """删除记录"""
        self.db.delete_item(item_id)
        self._refresh_panel(self.main_window._search_text)

    def _on_search(self, query: str):
        """搜索"""
        self._refresh_panel(query)

    def _on_theme_changed(self, theme: dict):
        """主题改变"""
        self.main_window.update_theme(theme)
        if self.settings_window:
            # 重新创建设置窗口以应用新主题
            pass

    def show_settings(self):
        """显示设置窗口"""
        if self.settings_window is not None:
            self.settings_window.close()
            self.settings_window = None

        current_settings = self.db.get_all_settings()
        stats = self.db.get_stats()
        theme = self.theme_manager.current_theme
        current_theme_key = self.theme_manager.current_key

        self.settings_window = SettingsWindow(
            current_settings, current_theme_key, stats, theme
        )

        # 连接信号
        self.settings_window.theme_change_requested.connect(
            self._on_settings_theme_change
        )
        self.settings_window.settings_saved.connect(self._on_settings_saved)
        self.settings_window.clear_all_requested.connect(self._on_clear_all)
        self.settings_window.glass_preview_requested.connect(
            self._on_glass_preview
        )

        self.settings_window.show()

        # 对设置窗口也应用玻璃效果
        enabled = self.db.get_setting("glass_enabled", "0") == "1"
        if enabled:
            opacity = int(self.db.get_setting("glass_opacity", "60"))
            blur = int(self.db.get_setting("glass_blur", "50"))
            App._apply_glass(int(self.settings_window.winId()), enabled, opacity, blur)

    def _on_settings_theme_change(self, key: str):
        """设置窗口中的主题切换（即时预览）"""
        self.theme_manager.set_theme(key)

    def _on_settings_saved(self, settings: dict):
        """设置保存"""
        for key, value in settings.items():
            self.db.set_setting(key, value)
        # 主题
        if "theme" in settings:
            self.theme_manager.set_theme(settings["theme"])
        # 重新注册快捷键
        self.register_hotkey()
        # 立即清理
        self._run_cleanup()
        # 同步开机自启
        self._sync_auto_start()
        # 应用毛玻璃
        self._apply_glass_to_all()

    def _on_glass_preview(self, enabled: bool, opacity: int, blur: int):
        """设置窗口中玻璃参数变化时的即时预览"""
        self._apply_glass_to_main(enabled, opacity, blur)
        if self.settings_window:
            hwnd = int(self.settings_window.winId())
            self._apply_glass(hwnd, enabled, opacity, blur)

    def _apply_glass_to_all(self):
        """对所有窗口应用当前毛玻璃设置"""
        enabled = self.db.get_setting("glass_enabled", "0") == "1"
        opacity = int(self.db.get_setting("glass_opacity", "60"))
        blur = int(self.db.get_setting("glass_blur", "50"))
        self._apply_glass_to_main(enabled, opacity, blur)

    def _sync_auto_start(self):
        """根据数据库设置同步开机自启快捷方式"""
        enabled = self.db.get_setting("auto_start", "0") == "1"
        set_auto_start(enabled)

    def _apply_glass_to_main(self, enabled: bool, opacity: int, blur: int):
        """对主窗口应用毛玻璃（API + 样式）"""
        hwnd = int(self.main_window.winId())
        self._apply_glass(hwnd, enabled, opacity, blur)
        # 同步更新 QSS 背景透明度
        self.main_window.set_glass_params(enabled, opacity, blur)

    @staticmethod
    def _apply_glass(hwnd: int, enabled: bool, opacity: int, blur: int):
        """底层调用玻璃效果 API"""
        apply_glass(hwnd, enabled=enabled, transparency=opacity, blur=blur)

    def _on_clear_all(self):
        """清空所有历史"""
        self.db.delete_all()
        self._refresh_panel()
        if self.settings_window:
            stats = self.db.get_stats()
            self.settings_window.update_stats(stats)

    def _run_cleanup(self):
        """执行清理"""
        days = int(self.db.get_setting("retention_days", "3"))
        max_items = int(self.db.get_setting("max_items", "200"))
        self.db.cleanup(days, max_items)

    def quit_app(self):
        """退出应用"""
        self.monitor.stop()
        ctypes.windll.user32.UnregisterHotKey(None, HOTKEY_ID)
        self.main_window.close()
        if self.settings_window:
            self.settings_window.close()
        QApplication.quit()
