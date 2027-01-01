"""
数据库模块 — SQLite 数据库操作
管理剪贴板历史记录的增删改查、搜索、清理
"""

import sqlite3
import os
import threading
from datetime import datetime, timedelta
from typing import Optional

DB_DIR = os.path.join(os.path.expanduser("~"), ".clipboard-history")
DB_PATH = os.path.join(DB_DIR, "clipboard.db")


def get_db_path() -> str:
    """获取数据库路径，确保目录存在"""
    os.makedirs(DB_DIR, exist_ok=True)
    return DB_PATH


class Database:
    """剪贴板历史数据库管理器（线程安全）"""

    def __init__(self):
        self._lock = threading.Lock()
        self._init_db()

    def _get_conn(self) -> sqlite3.Connection:
        os.makedirs(DB_DIR, exist_ok=True)
        conn = sqlite3.connect(DB_PATH)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        """初始化数据库表结构"""
        with self._lock:
            conn = self._get_conn()
            try:
                conn.executescript("""
                    CREATE TABLE IF NOT EXISTS clipboard_items (
                        id              INTEGER PRIMARY KEY AUTOINCREMENT,
                        content_type    TEXT NOT NULL CHECK(content_type IN ('text', 'image')),
                        text_content    TEXT,
                        image_blob      BLOB,
                        image_format    TEXT,
                        thumbnail_blob  BLOB,
                        char_count      INTEGER DEFAULT 0,
                        is_pinned       INTEGER DEFAULT 0,
                        created_at      TEXT NOT NULL,
                        accessed_at     TEXT NOT NULL
                    );

                    CREATE INDEX IF NOT EXISTS idx_clipboard_created
                        ON clipboard_items(created_at DESC);
                    CREATE INDEX IF NOT EXISTS idx_clipboard_pinned
                        ON clipboard_items(is_pinned);
                """)
                # 兼容旧数据库 / 新数据库：确保 content_hash 列和索引存在
                try:
                    conn.execute("""
                        ALTER TABLE clipboard_items ADD COLUMN content_hash TEXT
                    """)
                except sqlite3.OperationalError:
                    pass
                conn.execute("""
                    CREATE INDEX IF NOT EXISTS idx_clipboard_hash
                        ON clipboard_items(content_hash)
                """)
                conn.executescript("""

                    CREATE TABLE IF NOT EXISTS settings (
                        key   TEXT PRIMARY KEY,
                        value TEXT NOT NULL
                    );

                    INSERT OR IGNORE INTO settings(key, value) VALUES ('retention_days', '3');
                    INSERT OR IGNORE INTO settings(key, value) VALUES ('max_items', '200');
                    INSERT OR IGNORE INTO settings(key, value) VALUES ('theme', 'blue');
                    INSERT OR IGNORE INTO settings(key, value) VALUES ('hotkey', 'Ctrl+Shift+V');
                    INSERT OR IGNORE INTO settings(key, value) VALUES ('auto_start', '0');
                    INSERT OR IGNORE INTO settings(key, value) VALUES ('glass_enabled', '0');
                    INSERT OR IGNORE INTO settings(key, value) VALUES ('glass_opacity', '60');
                    INSERT OR IGNORE INTO settings(key, value) VALUES ('glass_blur', '50');
                """)
                conn.commit()
            finally:
                conn.close()

    # ---------- 设置操作 ----------

    def get_setting(self, key: str, default: str = "") -> str:
        with self._lock:
            conn = self._get_conn()
            try:
                row = conn.execute(
                    "SELECT value FROM settings WHERE key = ?", (key,)
                ).fetchone()
                return row["value"] if row else default
            finally:
                conn.close()

    def set_setting(self, key: str, value: str):
        with self._lock:
            conn = self._get_conn()
            try:
                conn.execute(
                    "INSERT OR REPLACE INTO settings(key, value) VALUES (?, ?)",
                    (key, value),
                )
                conn.commit()
            finally:
                conn.close()

    def get_all_settings(self) -> dict:
        with self._lock:
            conn = self._get_conn()
            try:
                rows = conn.execute("SELECT key, value FROM settings").fetchall()
                return {row["key"]: row["value"] for row in rows}
            finally:
                conn.close()

    # ---------- 记录操作 ----------

    def add_item(
        self,
        content_type: str,
        text_content: Optional[str] = None,
        image_blob: Optional[bytes] = None,
        image_format: Optional[str] = None,
        thumbnail_blob: Optional[bytes] = None,
        char_count: int = 0,
        content_hash: Optional[str] = None,
    ) -> int:
        """添加一条记录，返回新记录的 id"""
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._lock:
            conn = self._get_conn()
            try:
                cursor = conn.execute(
                    """INSERT INTO clipboard_items
                       (content_type, text_content, image_blob, image_format,
                        thumbnail_blob, char_count, is_pinned, created_at,
                        accessed_at, content_hash)
                       VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?, ?)""",
                    (content_type, text_content, image_blob, image_format,
                     thumbnail_blob, char_count, now, now, content_hash),
                )
                conn.commit()
                return cursor.lastrowid
            finally:
                conn.close()

    def find_by_hash(self, content_hash: str) -> Optional[dict]:
        """查找 hash 相同的记录（用于去重）"""
        if not content_hash:
            return None
        with self._lock:
            conn = self._get_conn()
            try:
                row = conn.execute(
                    "SELECT * FROM clipboard_items WHERE content_hash = ?",
                    (content_hash,),
                ).fetchone()
                return dict(row) if row else None
            finally:
                conn.close()

    def update_last_text(self, item_id: int):
        """更新记录的时间戳（去重时使用）"""
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._lock:
            conn = self._get_conn()
            try:
                conn.execute(
                    "UPDATE clipboard_items SET created_at = ?, accessed_at = ? WHERE id = ?",
                    (now, now, item_id),
                )
                conn.commit()
            finally:
                conn.close()

    def get_last_item(self) -> Optional[dict]:
        """获取最新一条记录（用于去重）"""
        with self._lock:
            conn = self._get_conn()
            try:
                row = conn.execute(
                    "SELECT * FROM clipboard_items ORDER BY id DESC LIMIT 1"
                ).fetchone()
                return dict(row) if row else None
            finally:
                conn.close()

    def get_items(
        self, search_query: str = "", limit: int = 200, offset: int = 0
    ) -> list[dict]:
        """获取记录列表，支持搜索文字内容"""
        with self._lock:
            conn = self._get_conn()
            try:
                if search_query.strip():
                    rows = conn.execute(
                        """SELECT * FROM clipboard_items
                           WHERE content_type = 'text'
                             AND text_content LIKE ?
                           ORDER BY is_pinned DESC, created_at DESC
                           LIMIT ? OFFSET ?""",
                        (f"%{search_query}%", limit, offset),
                    ).fetchall()
                else:
                    rows = conn.execute(
                        """SELECT * FROM clipboard_items
                           ORDER BY is_pinned DESC, created_at DESC
                           LIMIT ? OFFSET ?""",
                        (limit, offset),
                    ).fetchall()
                return [dict(r) for r in rows]
            finally:
                conn.close()

    def get_item_count(self) -> int:
        with self._lock:
            conn = self._get_conn()
            try:
                row = conn.execute(
                    "SELECT COUNT(*) as cnt FROM clipboard_items"
                ).fetchone()
                return row["cnt"]
            finally:
                conn.close()

    def get_item_by_id(self, item_id: int) -> Optional[dict]:
        with self._lock:
            conn = self._get_conn()
            try:
                row = conn.execute(
                    "SELECT * FROM clipboard_items WHERE id = ?", (item_id,)
                ).fetchone()
                return dict(row) if row else None
            finally:
                conn.close()

    def touch_item(self, item_id: int):
        """更新访问时间"""
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._lock:
            conn = self._get_conn()
            try:
                conn.execute(
                    "UPDATE clipboard_items SET accessed_at = ? WHERE id = ?",
                    (now, item_id),
                )
                conn.commit()
            finally:
                conn.close()

    def bump_item(self, item_id: int):
        """更新时间戳到此刻（使记录排到顶部）"""
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._lock:
            conn = self._get_conn()
            try:
                conn.execute(
                    "UPDATE clipboard_items SET created_at = ?, accessed_at = ? WHERE id = ?",
                    (now, now, item_id),
                )
                conn.commit()
            finally:
                conn.close()

    def toggle_pin(self, item_id: int) -> bool:
        """切换置顶状态，返回新状态"""
        with self._lock:
            conn = self._get_conn()
            try:
                row = conn.execute(
                    "SELECT is_pinned FROM clipboard_items WHERE id = ?", (item_id,)
                ).fetchone()
                if not row:
                    return False
                new_state = 1 if row["is_pinned"] == 0 else 0
                conn.execute(
                    "UPDATE clipboard_items SET is_pinned = ? WHERE id = ?",
                    (new_state, item_id),
                )
                conn.commit()
                return new_state == 1
            finally:
                conn.close()

    def delete_item(self, item_id: int):
        with self._lock:
            conn = self._get_conn()
            try:
                conn.execute(
                    "DELETE FROM clipboard_items WHERE id = ?", (item_id,)
                )
                conn.commit()
            finally:
                conn.close()

    def delete_all(self):
        with self._lock:
            conn = self._get_conn()
            try:
                conn.execute("DELETE FROM clipboard_items")
                conn.commit()
            finally:
                conn.close()

    def cleanup(self, retention_days: int, max_items: int):
        """清理过期和超量记录（保留置顶记录）"""
        with self._lock:
            conn = self._get_conn()
            try:
                cutoff = (datetime.now() - timedelta(days=retention_days)).strftime(
                    "%Y-%m-%d %H:%M:%S"
                )
                # 删除过期非置顶记录
                conn.execute(
                    """DELETE FROM clipboard_items
                       WHERE is_pinned = 0 AND created_at < ?""",
                    (cutoff,),
                )
                # 删除超出上限的非置顶记录（保留最新的 max_items 条）
                conn.execute(
                    """DELETE FROM clipboard_items
                       WHERE id NOT IN (
                           SELECT id FROM clipboard_items
                           ORDER BY is_pinned DESC, created_at DESC
                           LIMIT ?
                       )""",
                    (max_items,),
                )
                conn.commit()
                # 回收空间
                conn.execute("VACUUM")
            finally:
                conn.close()

    def get_stats(self) -> dict:
        """获取统计信息"""
        with self._lock:
            conn = self._get_conn()
            try:
                total = conn.execute(
                    "SELECT COUNT(*) as cnt FROM clipboard_items"
                ).fetchone()["cnt"]
                text_count = conn.execute(
                    "SELECT COUNT(*) as cnt FROM clipboard_items WHERE content_type='text'"
                ).fetchone()["cnt"]
                image_count = conn.execute(
                    "SELECT COUNT(*) as cnt FROM clipboard_items WHERE content_type='image'"
                ).fetchone()["cnt"]
                pinned = conn.execute(
                    "SELECT COUNT(*) as cnt FROM clipboard_items WHERE is_pinned=1"
                ).fetchone()["cnt"]
                # 数据库文件大小
                try:
                    db_size = os.path.getsize(DB_PATH)
                except OSError:
                    db_size = 0
                return {
                    "total": total,
                    "text_count": text_count,
                    "image_count": image_count,
                    "pinned": pinned,
                    "db_size": db_size,
                }
            finally:
                conn.close()
