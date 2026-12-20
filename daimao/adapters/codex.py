"""Register and remove this checkout's Codex command hooks."""

import fcntl
import json
import os
import shlex
import stat
from pathlib import Path

from .codex_hook import EVENTS

# Keep the exact command previously registered in hooks.json.
_SCRIPT = Path(__file__).resolve().parents[1] / "codex.py"


def _handler(event):
    command = shlex.join(["python3", "-I", str(_SCRIPT), "--daimao-codex-v1"])
    return {"type": "command", "command": command, "timeout": 1, "async": event != "SessionEnd"}


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("hooks.json: duplicate key")
    return obj


def _load(directory):
    try:
        fd = os.open("hooks.json", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    except FileNotFoundError:
        return {"hooks": {}}
    with os.fdopen(fd, encoding="utf-8") as stream:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("hooks.json: expected regular file")
        config = json.load(stream, object_pairs_hook=_unique)
    json.dumps(config, allow_nan=False)
    if not isinstance(config, dict) or not isinstance(config.setdefault("hooks", {}), dict):
        raise ValueError("hooks.json: expected hooks object")
    for event, groups in config["hooks"].items():
        if event not in EVENTS:
            continue
        if not isinstance(groups, list):
            raise ValueError(f"hooks.json: invalid groups for {event}")
        for group in groups:
            if not isinstance(group, dict) or not isinstance(group.get("hooks"), list):
                raise ValueError(f"hooks.json: invalid handler group for {event}")
            for handler in group["hooks"]:
                if not isinstance(handler, dict) or not isinstance(handler.get("type"), str):
                    raise ValueError(f"hooks.json: invalid handler for {event}")
                if handler["type"] == "command" and not isinstance(handler.get("command"), str):
                    raise ValueError(f"hooks.json: missing command for {event}")
    return config


def _save(directory, config):
    temp = ".hooks-" + os.urandom(12).hex()
    fd = os.open(temp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600, dir_fd=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(config, stream, indent=2, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, "hooks.json", src_dir_fd=directory, dst_dir_fd=directory)
    except BaseException:
        os.unlink(temp, dir_fd=directory)
        raise


def _manage(home, action):
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    directory = os.open(home.anchor or ".", flags)
    try:
        parts = home.parts[1:] if home.anchor else home.parts
        for part in parts:
            try:
                child = os.open(part, flags, dir_fd=directory)
            except FileNotFoundError:
                if action != "install":
                    return False
                os.mkdir(part, 0o700, dir_fd=directory)
                child = os.open(part, flags, dir_fd=directory)
            os.close(directory)
            directory = child
        fcntl.flock(directory, fcntl.LOCK_EX)
        config = _load(directory)
        hooks = config["hooks"]
        changed = False
        for event in EVENTS:
            groups = hooks.get(event, [])
            handler = _handler(event)
            matches = [group for group in groups if handler in group["hooks"]]
            if action == "status":
                if not matches:
                    return False
            elif action == "install" and not matches:
                hooks.setdefault(event, []).append({"hooks": [handler]})
                changed = True
            elif action == "uninstall" and matches:
                for group in matches:
                    group["hooks"] = [h for h in group["hooks"] if h != handler]
                    if group == {"hooks": []}:
                        groups.remove(group)
                if not groups:
                    del hooks[event]
                changed = True
        if changed:
            _save(directory, config)
        return changed or action == "status"
    finally:
        os.close(directory)


def install(home: Path) -> bool:
    """Return whether hooks.json changed."""
    return _manage(home, "install")


def uninstall(home: Path) -> bool:
    """Remove only unchanged handlers for this checkout."""
    return _manage(home, "uninstall")


def status(home: Path) -> bool:
    """Check registration only; trust is managed by Codex."""
    return _manage(home, "status")
