"""User data paths and Exec argument escaping for Linux desktop entries."""

import os
from pathlib import Path


def data_home():
    directory = Path(os.environ.get("XDG_DATA_HOME", ""))
    return directory if directory.is_absolute() else Path.home() / ".local/share"


def quote_exec(path):
    text = str(path)
    if any(c in text for c in "\r\n\0"):
        raise ValueError("unsupported path in desktop entry")
    text = text.replace("%", "%%")
    for c in ("\\", '"', "`", "$"):
        text = text.replace(c, "\\" + c)
    return '"' + text.replace("\\", "\\\\") + '"'
