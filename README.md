# 剪贴板历史管理器 · Clipboard History

一个 Windows 桌面剪贴板历史工具：常驻系统托盘，自动保存你复制过的**文本和图片**，随时呼出面板搜索、置顶、回贴。全部数据只存在本机 SQLite 中，不联网、不上传。

[![CI](https://github.com/jiiio9/clipboard-history/actions/workflows/ci.yml/badge.svg)](https://github.com/jiiio9/clipboard-history/actions/workflows/ci.yml)

![剪贴板历史管理器主界面](docs/screenshots/main.png)

> 截图使用合成演示数据（文字与图片均为脚本生成），不包含真实剪贴板内容。

## 功能

- **自动记录**：每 200ms 轮询系统剪贴板，文本同步捕获；图片在后台线程解码并生成缩略图，不阻塞界面。
- **一键呼出**：默认全局快捷键 `Ctrl + Shift + V` 显示 / 隐藏面板，快捷键可在设置中修改；Esc 快速收起。
- **搜索与置顶**：按关键词实时搜索文本记录；重要内容可置顶，置顶项永远排在最前；支持单条删除与清空全部。
- **回贴即复制**：点击历史卡片即可写回系统剪贴板，并自动重新置顶到最新位置。
- **自动清理**：默认保留最近 3 天、最多 200 条；每 10 分钟清理一次，过期或超量的非置顶记录自动删除，**置顶记录始终保留**。
- **个性化外观**：6 套主题（淡蓝 / 浅灰 / 暖橙 / 薄荷绿 / 薰衣紫 / 暗夜），无边框圆角窗口；可选 Windows 亚克力毛玻璃效果，并调节不透明度与模糊强度。
- **系统集成**：系统托盘常驻（关闭窗口不退出）、单实例保护、开机自启。

## 快速开始

免安装的预构建版本可从 [Releases](https://github.com/jiiio9/clipboard-history/releases/latest) 下载 `ClipboardHistory.exe`；也可以从源码运行：

```bash
# 环境：Windows 10/11，Python 3.11+
pip install -r requirements.txt
python main.py
```

启动后窗口默认收起到系统托盘，按 `Ctrl + Shift + V` 或点击托盘图标打开面板。

### 打包 exe

```bash
pip install pyinstaller
pyinstaller ClipboardHistory.spec
# 产物：dist/ClipboardHistory.exe
```

也可以直接运行仓库里的 `build.bat`（安装依赖 → PyInstaller 打包）。

### 运行测试

```bash
python -m unittest discover -s tests -v
```

测试只使用临时目录里的独立 sqlite 数据库，不会触碰你真实的历史记录；无需打开图形界面。

## 技术栈与结构

Python 3.11+ · PySide6（Qt 6）· SQLite（标准库 sqlite3）· PyInstaller · Win32 API（ctypes）

```
clipboard-history/
├── main.py                 入口：高 DPI、单实例（QSharedMemory）、Win32 热键消息过滤
├── app.py                  应用总控：托盘、全局热键、主题切换、毛玻璃预览、自动清理调度
├── clipboard_monitor.py    剪贴板监听：200ms 轮询、文本同步 / 图片异步处理、hash 去重
├── main_window.py          无边框主面板：标题栏、搜索框、置顶/普通分组、状态反馈
├── card_widget.py          历史卡片：文本省略展示 / 图片缩略图、置顶、删除按钮
├── settings_window.py      设置：保留天数、条数上限、主题、毛玻璃、快捷键、自启动
├── theme_manager.py        6 套主题样式表
├── glass_effect.py         Windows 亚克力毛玻璃（SetWindowCompositionAttribute）
├── database.py             数据层：SQLite 表结构、线程安全 CRUD、搜索、清理、统计
└── tests/test_database.py  数据层单元测试（13 项）
```

## 实现要点

- **线程安全的数据层**：所有数据库操作通过 `threading.Lock` 串行化；每次连接开启 WAL 与外键约束，减少界面线程与后台图片线程的锁竞争。
- **文本 / 图片双通道**：文本去重基于内容 hash；图片解码与缩略图生成放到子线程，通过 Qt 跨线程信号回到主线程落库，避免复制大图时界面卡顿。
- **无边框窗口 + 原生毛玻璃**：使用 Win32 `SetWindowCompositionAttribute` 实现亚克力背景；设置里可实时拖动滑块预览不透明度和模糊程度。
- **全局热键**：通过 `RegisterHotKey` 注册系统级快捷键，并在 Qt 原生事件过滤器中捕获 `WM_HOTKEY`。
- **自动清理策略**：按 `retention_days` 删除过期的非置顶记录，再按置顶优先 + 时间倒序保留最新 `max_items` 条，最后 `VACUUM` 回收空间。

## 数据与隐私

- 数据库位置：`%USERPROFILE%\.clipboard-history\clipboard.db`
- 只在本机读写，没有任何网络请求或账号体系。
- 剪贴板里可能包含密码、验证码等敏感内容：请勿在公用电脑上长期运行；可在设置中调低保留天数、减小条数上限，或随时「清空所有历史记录」。

## 已知限制

- 仅支持 Windows（依赖 Win32 热键与毛玻璃 API）。
- 搜索只匹配文本内容，不支持按图片内容搜索。
- 保留天数设置项为 1 / 3 / 5 天，条数上限可调；置顶记录不受自动清理影响，需要手动删除。
- exe 未做代码签名，首次运行 SmartScreen 可能提示未知发布者。

## AI 辅助声明

本项目在开发过程中使用了 AI 编程助手辅助完成部分代码编写、问题排查、测试补充与文档整理。AI 仅作为提升效率的辅助工具，项目的需求定义、方案取舍、测试验证与最终发布由作者负责；AI 辅助产出的内容可能存在疏漏，欢迎通过 Issue 反馈。

## License

[MIT](LICENSE) © 2027 Jiiio9
