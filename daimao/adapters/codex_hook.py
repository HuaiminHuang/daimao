"""Read one Codex callback and send only the allowed v1 event fields."""

import json
import os
import socket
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
    _observe()
