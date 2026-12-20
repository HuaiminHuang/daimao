"""Reject local material and likely credentials in Git's index, without printing file contents."""

import re
import subprocess
import sys
from pathlib import PurePosixPath

TEXT = {".py", ".js", ".mjs", ".cjs", ".json", ".md", ".yml", ".yaml", ".toml", ".txt", ".svg", ".sh"}
PRIVATE = {".scratch", ".local-blender", ".opencode", "review-local", "tiki-pet-2.0",
           ".codex", ".dsh", ".config", "node_modules", ".venv"}
SENSITIVE = re.compile(
    rb"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----"
    rb"|(?:github_pat_|gh[pousr]_|sk-)[A-Za-z0-9_-]{24,}"
    rb"|(?:AKIA|ASIA)[A-Z0-9]{16}\b"
    rb"|(?i:\b(?:[a-z0-9_]*api[_-]?key|access[_-]?token|password)\b[\"']?\s*[:=]\s*[\"']?[a-z0-9_-]{20,})"
    rb"|(?i:data:(?:image|video|audio)/)"
)


def git(*args):
    return subprocess.check_output(["git", *args])


def check(path, mode, oid):
    if mode not in ("100644", "100755"):
        return "只允许普通文件"
    p = PurePosixPath(path.lower())
    if (set(p.parts) & PRIVATE or p.is_relative_to("blender/local")
            or p.name.startswith((".credentials", ".env"))):
        return "本地配置或素材目录"
    if (p.match("test_*.py") or p.match("*.test.mjs")) and (p.parts[0] != "tests" or len(p.parts) != 3):
        return "测试请放在 tests/模块名/ 下"
    if p.suffix not in TEXT and (p.suffix or (mode != "100755" and p.name not in {".gitignore", "license"})):
        return "未登记的文件类型"
    if int(git("cat-file", "-s", oid)) > 1024 * 1024:
        return "超过 1 MiB"
    data = git("cat-file", "blob", oid)
    try:
        data.decode("utf-8")
    except UnicodeError:
        return "非 UTF-8 文本"
    if b"\0" in data:
        return "二进制文件"
    if SENSITIVE.search(data):
        return "疑似凭据或内嵌媒体"
    return None


def main():
    entries = git("ls-files", "--stage", "-z").split(b"\0")[:-1]
    failed = False
    for record in entries:
        meta, name = record.split(b"\t", 1)
        mode, oid, stage = meta.decode("ascii").split()
        path = name.decode("utf-8", "surrogateescape")
        reason = check(path, mode, oid) if stage == "0" else "未解决的冲突"
        if reason:
            failed = True
            print(f"{path!r}: {reason}", file=sys.stderr)
    if not failed:
        print(f"已检查 Git 索引中的 {len(entries)} 个文件")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
