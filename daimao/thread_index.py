"""Read short, local-only descriptions for the threads already observed by the panel."""

import os
import re
import sqlite3
import stat
import unicodedata
from contextlib import closing
from pathlib import Path

_SENSITIVE = re.compile(
    r"(?i)bearer\s+|sk-[\w-]{12}|gh[pousr]_|github_pat_|-----BEGIN |"
    r"(?:api[_-]?key|token|password|secret|密码|密钥)[\"']?\s*[:：=]"
)


def _plain(value):
    if not isinstance(value, str):
        return ""
    text = " ".join(value.split())
    text = "".join(c for c in text if unicodedata.category(c) not in ("Cf", "Cc"))
    return "已隐藏敏感内容" if _SENSITIVE.search(text) else text


def _short(text, limit):
    return text if len(text) <= limit else text[:limit - 1] + "…"


def previews(home: Path, threads: dict[int, str]) -> dict[int, tuple[str, str]]:
    if not threads:
        return {}
    try:
        versions = {int(m[1]): path for path in home.glob("state_*.sqlite")
                    if (m := re.fullmatch(r"state_(\d+)\.sqlite", path.name))}
        if not versions:
            return {}
        path = versions[max(versions)]
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid():
            return {}
        with closing(sqlite3.connect(path.absolute().as_uri() + "?mode=ro", uri=True, timeout=0.05)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            fields = {column[1] for column in db.execute("PRAGMA table_info(threads)")}
            columns = ["substr(" + name + ",1,256)" if name in fields else "NULL"
                       for name in ("name", "title", "preview")]
            numbers = {key: n for n, key in threads.items()}
            params = ",".join("?" * len(numbers))
            sql = f"SELECT id,{','.join(columns)} FROM threads WHERE id IN ({params})"
            result = {}
            for key, name, title, preview in db.execute(sql, tuple(numbers)):
                if key not in numbers:
                    continue
                heading = _plain(name) or _plain(title)
                intro = _plain(preview)
                if not heading:
                    heading = intro
                if not heading:
                    continue
                if intro == heading and len(heading) <= 24:
                    intro = ""
                result[numbers[key]] = (_short(heading, 24), _short(intro, 80))
            return result
    except (OSError, sqlite3.Error):
        return {}
