import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from test_sessions import A, B, C


def create_index(home):
    path = home / "state_5.sqlite"
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE threads (id TEXT PRIMARY KEY, name TEXT, title TEXT, preview TEXT)")
        db.executemany("INSERT INTO threads VALUES (?,?,?,?)", [
            (A, "检查报表", "原名", "核对今天的合计\n并标注差异"),
            (B, None, "修复布局", "修复布局"),
            (C, "其他对话", "不显示", "不显示"),
        ])
        db.commit()
    return path


class ThreadIndex(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)

    def test_only_requested_threads_are_read_without_changing_the_database(self):
        from daimao.thread_index import previews

        path = create_index(self.home)
        before = path.read_bytes(), path.stat().st_mtime_ns
        data = previews(self.home, {5: A, 1: B})
        self.assertEqual(data, {5: ("检查报表", "核对今天的合计 并标注差异"), 1: ("修复布局", "")})
        self.assertEqual((path.read_bytes(), path.stat().st_mtime_ns), before)
        self.assertEqual(list(self.home.iterdir()), [path])

    def test_missing_locked_incompatible_or_linked_index_falls_back_to_number(self):
        from daimao.thread_index import previews

        self.assertEqual(previews(self.home, {1: A}), {})
        self.assertFalse(list(self.home.iterdir()))
        path = create_index(self.home)
        with closing(sqlite3.connect(path)) as db:
            db.execute("BEGIN EXCLUSIVE")
            self.assertEqual(previews(self.home, {1: A}), {})
        path.rename(self.home / "other")
        path.symlink_to(self.home / "other")
        self.assertEqual(previews(self.home, {1: A}), {})
        (self.home / "state_10.sqlite").write_bytes(b"not a database")
        self.assertEqual(previews(self.home, {1: A}), {})

    def test_bounded_plain_text_and_sensitive_values_hidden(self):
        from daimao.thread_index import previews

        path = self.home / "state_12.sqlite"
        with closing(sqlite3.connect(path)) as db:
            db.execute("CREATE TABLE threads (id TEXT PRIMARY KEY, title TEXT, preview TEXT)")
            db.execute("INSERT INTO threads VALUES (?,?,?)", (A, "季\u202e度\n汇总", "说明" * 500))
            db.execute("INSERT INTO threads VALUES (?,?,?)", (B, "私有", "password: example-value"))
            db.commit()
        result = previews(self.home, {1: A, 2: B})
        self.assertEqual(result[1][0], "季度 汇总")
        self.assertLessEqual(len(result[1][1]), 80)
        self.assertNotIn("example-value", str(result))

    def test_long_untitled_thread_keeps_the_start_of_the_question(self):
        from daimao.thread_index import previews

        path = create_index(self.home)
        text = "比较两份导出记录，按日期汇总各项数据并检查合计和图表是否一致。"
        with closing(sqlite3.connect(path)) as db:
            db.execute("UPDATE threads SET name=NULL,title=?,preview=? WHERE id=?", (text, text, A))
            db.commit()
        title, intro = previews(self.home, {1: A})[1]
        self.assertTrue(title.startswith("比较"))
        self.assertEqual(intro, text)

    def test_credentials_in_titles_and_previews_are_not_rendered(self):
        from daimao.thread_index import previews

        path = create_index(self.home)
        with closing(sqlite3.connect(path)) as db:
            for value in ("DEMO_API_KEY='sample'", "-----BEGIN SAMPLE----- sample", "密钥：sample",
                          "Authorization: Bearer sample", "env_token = sample", "password=sample"):
                db.execute("UPDATE threads SET name=?,preview=? WHERE id=?", (value, value, A))
                db.commit()
                with self.subTest(value=value):
                    self.assertNotIn("sample", str(previews(self.home, {1: A})))
