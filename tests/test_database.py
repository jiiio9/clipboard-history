"""剪贴板历史管理器 · 数据层测试（纯 sqlite3，不依赖 PySide6 / 图形界面）。

运行：python -m unittest discover -s tests -v
每个用例使用独立的临时数据库目录，不会读写用户真实的历史记录。
"""
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import database as db_module
from database import Database


class DatabaseTestBase(unittest.TestCase):
    def setUp(self):
        self._orig_dir = db_module.DB_DIR
        self._orig_path = db_module.DB_PATH
        self.tmp = tempfile.mkdtemp(prefix="clipboard-test-")
        db_module.DB_DIR = self.tmp
        db_module.DB_PATH = os.path.join(self.tmp, "clipboard.db")
        self.db = Database()

    def tearDown(self):
        self.db.delete_all()
        db_module.DB_DIR = self._orig_dir
        db_module.DB_PATH = self._orig_path
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _set_created_at(self, item_id, value):
        conn = sqlite3.connect(db_module.DB_PATH)
        try:
            conn.execute(
                "UPDATE clipboard_items SET created_at = ? WHERE id = ?",
                (value, item_id),
            )
            conn.commit()
        finally:
            conn.close()


class SettingsTests(DatabaseTestBase):
    def test_default_settings(self):
        self.assertEqual(self.db.get_setting("retention_days"), "3")
        self.assertEqual(self.db.get_setting("max_items"), "200")
        self.assertEqual(self.db.get_setting("theme"), "blue")
        self.assertEqual(self.db.get_setting("hotkey"), "Ctrl+Shift+V")
        self.assertEqual(self.db.get_setting("glass_opacity"), "60")
        self.assertEqual(self.db.get_setting("missing_key", "fallback"), "fallback")

    def test_set_and_get_all_settings(self):
        self.db.set_setting("theme", "dark")
        self.assertEqual(self.db.get_setting("theme"), "dark")
        self.db.set_setting("max_items", "500")
        all_settings = self.db.get_all_settings()
        self.assertEqual(all_settings["theme"], "dark")
        self.assertEqual(all_settings["max_items"], "500")


class ItemTests(DatabaseTestBase):
    def test_add_and_find_text_item(self):
        item_id = self.db.add_item(
            "text", text_content="hello world", char_count=11, content_hash="h1"
        )
        item = self.db.get_item_by_id(item_id)
        self.assertEqual(item["content_type"], "text")
        self.assertEqual(item["text_content"], "hello world")
        self.assertEqual(item["char_count"], 11)
        self.assertEqual(item["is_pinned"], 0)
        self.assertTrue(item["created_at"])
        self.assertTrue(item["accessed_at"])
        self.assertEqual(self.db.find_by_hash("h1")["id"], item_id)
        self.assertIsNone(self.db.find_by_hash("not-exist"))
        self.assertIsNone(self.db.find_by_hash(""))
        self.assertEqual(self.db.get_item_count(), 1)

    def test_add_image_item(self):
        blob = b"\x89PNG\r\n\x1a\n fake image bytes"
        item_id = self.db.add_item(
            "image",
            image_blob=blob,
            image_format="PNG",
            thumbnail_blob=b"thumb",
            content_hash="img-hash",
        )
        item = self.db.get_item_by_id(item_id)
        self.assertEqual(item["content_type"], "image")
        self.assertEqual(bytes(item["image_blob"]), blob)
        self.assertEqual(bytes(item["thumbnail_blob"]), b"thumb")
        self.assertEqual(item["image_format"], "PNG")
        self.assertIsNone(item["text_content"])
        self.assertEqual(self.db.find_by_hash("img-hash")["id"], item_id)

    def test_invalid_content_type_rejected(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.add_item("video", text_content="nope")

    def test_bump_moves_item_to_top(self):
        first = self.db.add_item("text", text_content="first", content_hash="a")
        second = self.db.add_item("text", text_content="second", content_hash="b")
        # created_at 只有秒级精度：把两条旧记录错开到不同时间，避免同秒并列
        self._set_created_at(first, "2020-01-01 00:00:00")
        self._set_created_at(second, "2020-01-02 00:00:00")
        self.db.bump_item(first)
        # get_items 按 created_at DESC 排序：被 bump 的记录排到最前
        self.assertEqual(self.db.get_items()[0]["id"], first)
        self.assertEqual(self.db.get_item_by_id(first)["created_at"], self.db.get_item_by_id(first)["accessed_at"])
        # get_last_item 是按自增 id 取最后插入的一条，与 bump 无关
        self.assertEqual(self.db.get_last_item()["id"], second)

    def test_search_only_matches_text(self):
        py = self.db.add_item("text", text_content="Python 学习笔记", content_hash="p")
        gh = self.db.add_item("text", text_content="GitHub Actions 教程", content_hash="g")
        self.db.add_item("image", image_blob=b"png-bytes", image_format="PNG", content_hash="i")

        self.assertEqual(self.db.get_item_count(), 3)
        self.assertEqual(len(self.db.get_items()), 3)
        self.assertEqual(len(self.db.get_items(search_query="   ")), 3)

        hits = self.db.get_items(search_query="Python")
        self.assertEqual([h["id"] for h in hits], [py])
        self.assertEqual([h["id"] for h in self.db.get_items(search_query="GitHub")], [gh])
        self.assertEqual(self.db.get_items(search_query="png-bytes"), [])

    def test_pinned_items_come_first(self):
        older = self.db.add_item("text", text_content="older", content_hash="o")
        self.db.add_item("text", text_content="newer", content_hash="n")
        self.db.toggle_pin(older)
        items = self.db.get_items()
        self.assertEqual(items[0]["id"], older)
        self.assertEqual(items[1]["text_content"], "newer")

    def test_toggle_pin(self):
        item_id = self.db.add_item("text", text_content="pin me", content_hash="pin")
        self.assertTrue(self.db.toggle_pin(item_id))
        self.assertEqual(self.db.get_item_by_id(item_id)["is_pinned"], 1)
        self.assertFalse(self.db.toggle_pin(item_id))
        self.assertEqual(self.db.get_item_by_id(item_id)["is_pinned"], 0)
        self.assertFalse(self.db.toggle_pin(999999), "不存在的记录返回 False 且不抛异常")

    def test_delete_item_and_delete_all(self):
        a = self.db.add_item("text", text_content="a", content_hash="a")
        b = self.db.add_item("text", text_content="b", content_hash="b")
        self.db.delete_item(a)
        self.assertIsNone(self.db.get_item_by_id(a))
        self.assertEqual(self.db.get_item_count(), 1)
        self.assertEqual(self.db.get_item_by_id(b)["text_content"], "b")
        self.db.delete_all()
        self.assertEqual(self.db.get_item_count(), 0)

    def test_stats(self):
        a = self.db.add_item("text", text_content="a", content_hash="a")
        self.db.add_item("text", text_content="b", content_hash="b")
        self.db.add_item("image", image_blob=b"img", image_format="PNG", content_hash="c")
        self.db.toggle_pin(a)
        stats = self.db.get_stats()
        self.assertEqual(stats["total"], 3)
        self.assertEqual(stats["text_count"], 2)
        self.assertEqual(stats["image_count"], 1)
        self.assertEqual(stats["pinned"], 1)
        self.assertGreater(stats["db_size"], 0)


class CleanupTests(DatabaseTestBase):
    def test_retention_deletes_old_unpinned_but_keeps_pinned(self):
        old_plain = self.db.add_item("text", text_content="old plain", content_hash="1")
        old_pinned = self.db.add_item("text", text_content="old pinned", content_hash="2")
        fresh = self.db.add_item("text", text_content="fresh", content_hash="3")
        self._set_created_at(old_plain, "2020-01-01 00:00:00")
        self._set_created_at(old_pinned, "2020-01-01 00:00:00")
        self.db.toggle_pin(old_pinned)

        self.db.cleanup(retention_days=3, max_items=200)

        remaining = {it["id"] for it in self.db.get_items()}
        self.assertEqual(remaining, {old_pinned, fresh})

    def test_max_items_keeps_pinned_and_latest(self):
        pinned_old = self.db.add_item("text", text_content="pinned old", content_hash="1")
        old = self.db.add_item("text", text_content="old", content_hash="2")
        mid = self.db.add_item("text", text_content="mid", content_hash="3")
        newest = self.db.add_item("text", text_content="newest", content_hash="4")
        self._set_created_at(pinned_old, "2027-01-01 08:00:00")
        self._set_created_at(old, "2027-01-01 09:00:00")
        self._set_created_at(mid, "2027-01-01 10:00:00")
        self._set_created_at(newest, "2027-01-01 11:00:00")
        self.db.toggle_pin(pinned_old)

        self.db.cleanup(retention_days=36500, max_items=2)

        remaining = {it["id"] for it in self.db.get_items()}
        self.assertEqual(remaining, {pinned_old, newest})


if __name__ == "__main__":
    unittest.main(verbosity=2)
