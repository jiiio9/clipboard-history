"""
剪贴板监听器 — 监听系统剪贴板变化
文字同步捕获，图片异步（子线程）处理
"""

import hashlib
import re
import base64
import threading
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QObject, Signal, QTimer, QUrl, QBuffer, Qt, Slot
from PySide6.QtGui import QImage, QImageReader
from PySide6.QtWidgets import QApplication

IMAGE_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp', '.ico', '.tiff', '.tif'}


class ClipboardMonitor(QObject):
    """剪贴板监听器"""

    new_item = Signal(dict)
    _image_ready = Signal(dict)  # 子线程 → 主线程

    def __init__(self, parent=None):
        super().__init__(parent)
        self.clipboard = QApplication.clipboard()
        self._paused = False
        self._processing = False  # 图片处理中锁

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._poll)
        self._timer.setInterval(200)  # 更快响应

        self._prev_text: str = ""
        self._prev_image_hash: str = ""

        # 跨线程信号：子线程发 → 主线程收
        self._image_ready.connect(self._on_image_done, Qt.ConnectionType.QueuedConnection)

    def start(self):
        self._timer.start()

    def stop(self):
        self._timer.stop()

    def pause(self):
        self._paused = True

    def resume(self):
        self._paused = False
        self._prev_text = self._get_clipboard_text()

    # ================================================================
    #  轮询（主线程）
    # ================================================================

    def _poll(self):
        if self._paused:
            return

        mime = self.clipboard.mimeData()
        if mime is None:
            return

        # ── 1. 原始图片 → 子线程处理 ──
        if mime.hasImage():
            if self._processing:
                return  # 上一张还在处理中
            image = self.clipboard.image()
            if not image.isNull():
                self._processing = True
                threading.Thread(
                    target=self._process_image, args=(image,),
                    daemon=True,
                ).start()
                return

        # ── 2. HTML base64 图片 → 子线程处理 ──
        if mime.hasHtml():
            if self._processing:
                return
            image = self._extract_html_image(mime.html())
            if image is not None:
                self._processing = True
                threading.Thread(
                    target=self._process_image, args=(image,),
                    daemon=True,
                ).start()
                return

        # ── 3. 文件路径图片 → 子线程处理 ──
        if mime.hasUrls():
            if self._processing:
                return
            image = self._extract_url_image(mime.urls())
            if image is not None:
                self._processing = True
                threading.Thread(
                    target=self._process_image, args=(image,),
                    daemon=True,
                ).start()
                return

        # ── 4. 文字 → 主线程同步（极快）──
        if mime.hasText():
            self._capture_text(mime.text())

    # ================================================================
    #  图片处理（子线程）→ _image_ready 信号发回主线程
    # ================================================================

    def _process_image(self, image: QImage):
        """子线程：hash / 缩略图 / 压缩"""
        try:
            h = self._fast_hash(image)
            if h == self._prev_image_hash:
                self._processing = False
                return
            self._prev_image_hash = h
            self._prev_text = ""

            thumb = image.scaled(
                120, 120,
                aspectMode=Qt.AspectRatioMode.KeepAspectRatio,
                mode=Qt.TransformationMode.SmoothTransformation,
            )
            thumb_bytes = self._to_png(thumb)
            img_bytes = self._to_jpeg(image, 85)
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            # 跨线程发射信号，PySide6 自动排队到主线程
            self._image_ready.emit({
                "content_type": "image",
                "text_content": None,
                "image_blob": img_bytes,
                "image_format": "jpeg",
                "thumbnail_blob": thumb_bytes,
                "char_count": 0,
                "created_at": now,
                "content_hash": h,
            })
        except Exception:
            self._processing = False

    @Slot(dict)
    def _on_image_done(self, data: dict):
        """主线程：接收子线程处理完的图片数据"""
        self.new_item.emit(data)
        self._processing = False

    # ================================================================
    #  文字捕获（主线程，瞬间完成）
    # ================================================================

    def _capture_text(self, text: str):
        text = text.strip()
        if not text:
            return
        if text == self._prev_text:
            return
        self._prev_text = text
        self._prev_image_hash = ""

        if len(text) > 50000:
            text = text[:50000] + "..."

        text_hash = hashlib.sha256(text.encode()).hexdigest()

        self.new_item.emit({
            "content_type": "text",
            "text_content": text,
            "image_blob": None,
            "image_format": None,
            "thumbnail_blob": None,
            "char_count": len(text),
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "content_hash": text_hash,
        })

    # ================================================================
    #  HTML / URL 图片提取
    # ================================================================

    @staticmethod
    def _extract_html_image(html: str) -> QImage | None:
        match = re.search(r'src=["\']data:image/\w+;base64,([^"\']+)["\']', html)
        if not match:
            return None
        try:
            data = base64.b64decode(match.group(1))
            image = QImage()
            if image.loadFromData(data):
                return image
        except Exception:
            pass
        return None

    @staticmethod
    def _extract_url_image(urls: list[QUrl]) -> QImage | None:
        for url in urls:
            if not url.isLocalFile():
                continue
            path = url.toLocalFile()
            ext = Path(path).suffix.lower()
            if ext not in IMAGE_EXTENSIONS:
                continue
            reader = QImageReader(path)
            reader.setAutoTransform(True)
            image = reader.read()
            if not image.isNull():
                return image
        return None

    # ================================================================
    #  工具方法
    # ================================================================

    def _get_clipboard_text(self) -> str:
        mime = self.clipboard.mimeData()
        if mime and mime.hasText():
            t = mime.text()
            return t.strip() if t else ""
        return ""

    @staticmethod
    def _fast_hash(image: QImage) -> str:
        """64x64 PNG 编码 → SHA-256"""
        small = image.scaled(64, 64,
                             aspectMode=Qt.AspectRatioMode.KeepAspectRatio,
                             mode=Qt.TransformationMode.FastTransformation)
        buf = QBuffer()
        buf.open(QBuffer.ReadWrite)
        small.save(buf, "PNG")
        return hashlib.sha256(buf.data().data()).hexdigest()

    @staticmethod
    def _to_png(image: QImage) -> bytes:
        buf = QBuffer()
        buf.open(QBuffer.ReadWrite)
        image.save(buf, "PNG")
        return buf.data().data()

    @staticmethod
    def _to_jpeg(image: QImage, quality: int = 85) -> bytes:
        buf = QBuffer()
        buf.open(QBuffer.ReadWrite)
        image.save(buf, "JPEG", quality)
        return buf.data().data()

    @staticmethod
    def copy_to_clipboard(data: dict):
        clipboard = QApplication.clipboard()
        if data["content_type"] == "text":
            clipboard.setText(data["text_content"])
        elif data["content_type"] == "image":
            image = QImage()
            image.loadFromData(data["image_blob"])
            if not image.isNull():
                clipboard.setImage(image)
