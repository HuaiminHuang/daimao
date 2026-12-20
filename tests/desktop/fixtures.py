"""Synthetic Codex sessions and their local thread index."""

import sqlite3
from contextlib import closing

A = "01900000-0000-7000-8000-000000000001"
B = "01900000-0000-7000-8000-000000000002"
C = "01900000-0000-7000-8000-000000000003"


def packet(session, event="start", **fields):
    return dict(source="codex", event=event, session=session, turn="one") | fields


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
