@echo off
chcp 65001 >nul
echo ============================================
echo   剪贴板历史管理器 - 打包构建脚本
echo ============================================
echo.

:: Step 1: Check Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [错误] 未找到 Python，请先安装 Python 3.11+
    echo 下载地址: https://www.python.org/downloads/
    pause
    exit /b 1
)
echo [✓] Python 已就绪
echo.

:: Step 2: Install dependencies (skip venv for simplicity)
echo [1/4] 安装依赖...
pip install --upgrade pip --quiet
pip install -i https://mirrors.aliyun.com/pypi/simple/ --trusted-host mirrors.aliyun.com pyside6 Pillow pyinstaller --quiet
echo [✓] 依赖安装完成
echo.

:: Step 3: Generate icon
echo [2/4] 生成图标...
python -c "from PIL import Image; img=Image.open('assets/icon.png'); img.save('assets/icon.ico',format='ICO',sizes=[(256,256),(128,128),(64,64),(48,48),(32,32),(16,16)]); print('ICO generated')"
echo [✓] 图标已生成
echo.

:: Step 4: Clean old builds
echo [3/4] 清理旧构建...
if exist "build" rmdir /s /q build
if exist "dist" rmdir /s /q dist
echo [✓] 清理完成
echo.

:: Step 5: Build with PyInstaller
echo [4/4] 开始打包（需要几分钟）...
pyinstaller --onefile --windowed ^
    --name "ClipboardHistory" ^
    --icon "assets/icon.ico" ^
    --add-data "assets/icon.png;assets" ^
    --hidden-import PySide6.QtCore ^
    --hidden-import PySide6.QtGui ^
    --hidden-import PySide6.QtWidgets ^
    --exclude-module PySide6.QtQml ^
    --exclude-module PySide6.QtQuick ^
    --exclude-module PySide6.QtWebEngine ^
    --exclude-module PySide6.QtWebChannel ^
    --exclude-module PySide6.QtBluetooth ^
    --exclude-module PySide6.QtNfc ^
    --exclude-module PySide6.QtSensors ^
    --exclude-module PySide6.QtSerialPort ^
    --exclude-module PySide6.QtWebSockets ^
    --exclude-module PySide6.Qt3DAnimation ^
    --exclude-module PySide6.Qt3DCore ^
    --exclude-module PySide6.Qt3DExtras ^
    --exclude-module PySide6.Qt3DInput ^
    --exclude-module PySide6.Qt3DLogic ^
    --exclude-module PySide6.Qt3DRender ^
    main.py

if %errorlevel% neq 0 (
    echo.
    echo [错误] 打包失败，请检查上方错误信息
    pause
    exit /b 1
)

echo.
echo ============================================
echo   打包成功！
echo   输出文件: dist\ClipboardHistory.exe
echo ============================================
echo.
echo 双击 ClipboardHistory.exe 即可运行
echo.

pause
