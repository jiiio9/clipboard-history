"""
毛玻璃效果模块 — Windows Acrylic/Glass 背景
"""

import ctypes
import ctypes.wintypes


# ── MARGINS 结构（用于 DwmExtendFrameIntoClientArea）──

class MARGINS(ctypes.Structure):
    _fields_ = [
        ("cxLeftWidth",   ctypes.c_int),
        ("cxRightWidth",  ctypes.c_int),
        ("cyTopHeight",   ctypes.c_int),
        ("cyBottomHeight", ctypes.c_int),
    ]


# ── ACCENTPOLICY 结构（用于 SetWindowCompositionAttribute）──

class ACCENTPOLICY(ctypes.Structure):
    _fields_ = [
        ("AccentState",   ctypes.c_uint),
        ("AccentFlags",   ctypes.c_uint),
        ("GradientColor", ctypes.c_uint),
        ("AnimationId",   ctypes.c_uint),
    ]


class WINCOMPATTRDATA(ctypes.Structure):
    _fields_ = [
        ("Attribute",  ctypes.c_int),
        ("Data",       ctypes.POINTER(ACCENTPOLICY)),
        ("SizeOfData", ctypes.c_size_t),
    ]


ACCENT_DISABLED                 = 0
ACCENT_ENABLE_BLURBEHIND        = 3
ACCENT_ENABLE_ACRYLICBLURBEHIND = 4

WCA_ACCENT_POLICY = 19


def apply_glass(hwnd: int, enabled: bool = True,
                transparency: int = 60, blur: int = 50):
    """
    对窗口应用毛玻璃效果。
    transparency: 0=不透明 → 100=全透明
    blur:         0=无模糊 → 100=最强模糊
    """

    # ── 第一步：扩展玻璃框架到整个客户区 ──
    DwmExtendFrameIntoClientArea = ctypes.windll.dwmapi.DwmExtendFrameIntoClientArea
    if enabled:
        margins = MARGINS(-1, -1, -1, -1)  # 整窗变玻璃
    else:
        margins = MARGINS(0, 0, 0, 0)      # 恢复正常
    DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(margins))

    # ── 第二步：设置模糊叠加效果 ──
    accent = ACCENTPOLICY()
    if enabled:
        # 使用亚克力模糊，但梯度色 alpha 保持很轻以避免强制不透明
        accent.AccentState = ACCENT_ENABLE_ACRYLICBLURBEHIND
        # 模糊度 → 叠加层 alpha（范围 5~80，很轻）
        tint = max(5, min(80, int(blur * 0.8)))
        # 中灰色半透明叠加：ARGB
        accent.GradientColor = (tint << 24) | (0x30 << 16) | (0x30 << 8) | 0x30
    else:
        accent.AccentState = ACCENT_DISABLED
        accent.GradientColor = 0

    data = WINCOMPATTRDATA()
    data.Attribute = WCA_ACCENT_POLICY
    data.Data = ctypes.pointer(accent)
    data.SizeOfData = ctypes.sizeof(accent)

    ctypes.windll.user32.SetWindowCompositionAttribute(
        ctypes.wintypes.HWND(hwnd), ctypes.byref(data)
    )


def remove_glass(hwnd: int):
    apply_glass(hwnd, enabled=False)
