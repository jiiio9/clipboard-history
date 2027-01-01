"""
剪贴板历史管理器 — 入口文件
Windows 桌面应用，常驻系统托盘，记录剪贴板历史
"""

import sys
import ctypes
import ctypes.wintypes

from PySide6.QtCore import QAbstractNativeEventFilter, Qt
from PySide6.QtWidgets import QApplication, QMessageBox
from PySide6.QtCore import QSharedMemory

from app import App, HOTKEY_ID, WM_HOTKEY


# ============================================================
# 单实例检测
# ============================================================

def check_single_instance() -> bool:
    """检查是否已有实例在运行"""
    global _shared_mem
    _shared_mem = QSharedMemory("ClipboardHistoryApp")
    if _shared_mem.attach():
        return False
    if not _shared_mem.create(1):
        return False
    return True


# ============================================================
# Windows 消息过滤器（捕获 WM_HOTKEY）
# ============================================================

class HotkeyFilter(QAbstractNativeEventFilter):
    """原生事件过滤器，捕获 WM_HOTKEY"""

    def __init__(self, app: App):
        super().__init__()
        self._app = app

    def nativeEventFilter(self, event_type, message):
        if event_type == "windows_generic_MSG":
            msg = ctypes.wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID:
                self._app.handle_hotkey()
                return True, 0
        return False, 0


# ============================================================
# 主入口
# ============================================================

def main():
    # 高 DPI 支持
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("ClipboardHistory")
    app.setApplicationDisplayName("剪贴板历史管理器")

    # 单实例检测
    if not check_single_instance():
        QMessageBox.warning(
            None, "剪贴板历史管理器",
            "剪贴板历史管理器已经在运行中。\n请在系统托盘找到该应用。"
        )
        sys.exit(0)

    # 创建应用
    clipboard_app = App()

    # 注册全局快捷键
    clipboard_app.register_hotkey()

    # 安装原生事件过滤器
    hotkey_filter = HotkeyFilter(clipboard_app)
    app.installNativeEventFilter(hotkey_filter)

    # 运行
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
