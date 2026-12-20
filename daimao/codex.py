"""Codex hook observer and user configuration."""

import fcntl
import json
import os
import shlex
import signal
import socket
import stat
import struct
import sys
from pathlib import Path

EVENTS = {
    "UserPromptSubmit": "start",
    "PreModelRequest": "thinking",
    "PostModelRequest": "step_end",
    "PreCompact": "thinking",
    "PostCompact": "step_end",
    "PreToolUse": "tool_start",
    "PostToolUse": "tool_end",
    "PermissionRequest": "permission",
    "Stop": "stopping",
    "Interrupt": "interrupted",
    "SessionEnd": "session_end",
}


def _identifier(value):
    if not isinstance(value, str) or not 1 <= len(value) <= 256 or not value.strip():
        raise ValueError("invalid identifier")
    return value


def _observe():
    limit = 4 * 1024 * 1024
    raw = sys.stdin.buffer.read(limit + 1)
    if len(raw) > limit:
        return
    data = json.loads(raw.decode("utf-8"))
    if data.get("agent_id") is not None:
        return
    # Desktop thread/sample also submits a prompt, in an ephemeral session.
    # Only explicit null identifies this class; older hosts may omit the key.
    if data.get("transcript_path", "") is None and os.environ.get("DAIMAO_CODEX_EPHEMERAL") != "1":
        return
    event = EVENTS[data["hook_event_name"]]
    packet = dict(source="codex", event=event, session=_identifier(data["session_id"]))
    if event != "session_end":
        packet["turn"] = _identifier(data["turn_id"])
    if event in ("tool_start", "tool_end"):
        packet["id"] = _identifier(data["tool_use_id"])
    elif data["hook_event_name"] in ("PreModelRequest", "PostModelRequest") and data.get("kind") == "sampling":
        # One generation may be retried. Don't send provider IDs, errors or usage.
        number, request = data.get("attempt_number"), data.get("request_id")
        if (type(number) is int and 1 <= number <= 0xFFFFFFFF
                and isinstance(request, str) and request.strip() and len(f"{number}:{request}") <= 256):
            packet["id"] = f"{number}:{request}"
            if event == "step_end" and data.get("status") == "failed":
                packet["event"] = "step_failed"
    line = (json.dumps(packet, ensure_ascii=False) + "\n").encode()
    if len(line) > 4096:
        return

    runtime = os.environ.get("XDG_RUNTIME_DIR", "")
    directory = Path(runtime) / "daimao" if os.path.isabs(runtime) else Path(f"/tmp/daimao-{os.getuid()}")
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.settimeout(0.05)
        client.connect(str(directory / "events.sock"))
        # A different user could have pre-created the /tmp fallback.
        _, uid, _ = struct.unpack("iII", client.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
        if uid == os.getuid():
            client.sendall(line)


if __name__ == "__main__":
    try:
        signal.signal(signal.SIGALRM, lambda *_: os._exit(0))
        signal.setitimer(signal.ITIMER_REAL, 0.4)
        _observe()
    except (Exception, KeyboardInterrupt):
        pass  # Observation must never affect a hook decision.
    sys.exit(0)


def _handler(event):
    command = shlex.join(["python3", "-I", str(Path(__file__).resolve()), "--daimao-codex-v1"])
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
