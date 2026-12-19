"""Run with python3 dsh_pack.py. Build the two pet/ entries for dsh-pet v0.4.14."""

import hashlib
import json
import os
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from daimao.release import LOCAL_ROOT

ROOT = Path(os.getenv("DAIMAO_ASSETS") or LOCAL_ROOT)
FPS = 30
PACK = ROOT / "dsh-pet"
MEDIA = PACK / "daimao-animation"
CONFIG = PACK / "daimao-config.json"
ANIMATIONS = {
    "idle": ["Idle"],
    "turn": [],
    "drag": ["Drag"],
    "clicks": ["Pet", "Caught", "Wave"],
    "moves": {
        "default": {"minDist": 60, "maxDist": 240, "margin": 20, "leadSec": 2, "tailSec": 2},
        "actions": [],
    },
    "categories": [
        {"id": "日常", "weight": 20, "actions": [
            "Look", "Wave", "Bow", "Listen", "Rub", "FoxtailIdle", "Peekaboo",
            "Wash", "CupEar", "Hesitate", "Hush",
        ]},
        {"id": "户外", "weight": 0, "actions": ["Walk", "Side", "Trail", "Row", "Duckling", "Harvest", "Bloom"]},
        {"id": "玩耍", "weight": 0, "actions": ["Nibble", "Toss", "Fumble", "ReachHop", "DozePeek"]},
        {"id": "战斗", "weight": 0, "actions": ["Boxer", "FanStrike", "Parasol", "Dizzy", "Potion"]},
        {"id": "小剧场", "weight": 0, "actions": [
            "Drum", "Gong", "Shades", "Ten", "Clear", "Photo", "Dance", "Foxtail", "Flutter",
            "Horn", "Shuffle", "Encore",
        ]},
    ],
    "events": {
        "balance": ["Idle"] * 6,  # Required pool, disabled on the instance.
        # thinking, working, tool result (review), waiting, success, error.
        "workStatus": ["Thinking", "Working", "Thinking", "Waiting", "Done", "Error"],
    },
    "sleep": [{"start": ["SleepIn"], "loop": ["Sleep"], "end": ["SleepOut"]}],
}
# The host plays each category item on its own, so cuts between a facing
# change and the next front-facing animation must live inside the file.
REELS = {
    "Side": ["SideIn", "SideRun", "SideRun", "SideLook", "SideOut"],
    "Working": ["Working", "Working", "Groove"],
}
CONFIG_DATA = {
    "pets": [
        {
            "id": "daimao",
            "name": "呆猫",
            "size": 462,
            "display": "both",
            "balanceEnabled": False,
            "whisperEnabled": False,
            "workStatusEnabled": True,
            "fixedEnabled": True,
            "position": {"corner": "top-right", "marginX": 24, "marginY": 100},
        }
    ],
    "animations": ANIMATIONS,
    "animationWeights": {"idle": 80, "turn": 0, "move": 0},
    "workStatusTexts": [["思考中"], ["执行中"], ["查看工具返回"], ["等你确认"], ["完成了"], ["出错了"]],
}
FFMPEG = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-filter_threads", "1", "-threads", "1"]
ENCODE = [
    "-vf",
    "scale=576:576:flags=lanczos,format=yuva420p,pad=1024:576:224:0:color=black@0,setsar=1",
    "-c:v",
    "libvpx-vp9",
    "-pix_fmt",
    "yuva420p",
    "-threads",
    "2",
    "-deadline",
    "good",
    "-cpu-used",
    "2",
    "-crf",
    "15",
    "-b:v",
    "0",
    "-auto-alt-ref",
    "0",
]


def references(a):
    pools = [a[k] for k in ("idle", "turn", "drag", "clicks")]
    pools.extend(c["actions"] for c in a["categories"])
    pools.extend(a["events"].values())
    for group in a["sleep"]:
        pools.extend(group.values())
    return {name for pool in pools for name in pool}


def plan():
    data = json.loads((ROOT / "manifest.json").read_text(encoding="utf8"))
    clips = {c["name"]: c for c in data["clips"]}
    if data["fps"] != FPS or len(clips) != len(data["clips"]):
        raise ValueError(f"Expected {FPS} fps and unique clip names")
    names = references(ANIMATIONS)
    for directory, allowed in [(PACK, {CONFIG, MEDIA}), (MEDIA, {MEDIA / f"{n}.webm" for n in names})]:
        if directory.is_symlink():
            raise ValueError(f"Unexpected package link: {directory}")
        if directory.exists():
            for path in directory.iterdir():
                if path not in allowed or path.is_symlink():
                    raise ValueError(f"Unexpected package entry: {path}")
    jobs = []
    for name in sorted(names):
        frames = []
        for part in REELS.get(name, [name]):
            clip = clips[part]
            count = clip["frames"]
            if type(count) is not int or count < 1:
                raise ValueError(f"Invalid frame count: {part}")
            if part in ("Working", "Groove") and clip["kind"] != "loop":
                raise ValueError(f"Expected loop: {part}")
            if (
                part in ("Drag", "Thinking", "Waiting", "Sleep", "SideRun", "SideLook")
                and clip["kind"] != "hold"
            ):
                raise ValueError(f"Expected looping hold: {part}")
            folder = ROOT / "frames" / part
            frames.extend(folder / f"{i:04}.png" for i in range(1, count + 1))
        digest = hashlib.sha256(json.dumps([name, len(frames), FPS, ENCODE]).encode())
        for frame in frames:
            png = frame.read_bytes()
            if (
                png[:8] != b"\x89PNG\r\n\x1a\n"
                or png[16:24] != struct.pack(">II", 768, 768)
                or png[25:26] != b"\x06"
            ):
                raise ValueError(f"Expected 768x768 RGBA PNG: {frame}")
            digest.update(png)
        jobs.append((name, frames, digest.hexdigest()))
    return jobs


def valid(path, count, digest):
    if not path.is_file():
        return False
    try:
        probe = json.loads(
            subprocess.check_output(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-threads",
                    "1",
                    "-show_streams",
                    "-show_format",
                    "-show_entries",
                    "stream=codec_name,r_frame_rate,width,height,time_base:format=duration:"
                    "format_tags=SOURCE_SHA256:packet=pts",
                    "-of",
                    "json",
                    path,
                ],
                stderr=subprocess.PIPE,
            )
        )
        (stream,) = probe["streams"]
        if (
            probe["format"]["tags"]["SOURCE_SHA256"] != digest
            or stream["codec_name"] != "vp9"
            or stream["r_frame_rate"] != f"{FPS}/1"
            or stream["time_base"] != "1/1000"
            or len(probe["packets"]) != count
            or any(p["pts"] != round(i * 1000 / FPS) for i, p in enumerate(probe["packets"]))
            or abs(float(probe["format"]["duration"]) - count / FPS) > .001
            or (stream["width"], stream["height"]) != (1024, 576)
        ):
            return False
        # Native VP9 decoding can silently omit WebM alpha. Decode every plane via libvpx.
        with subprocess.Popen(
            [
                *FFMPEG,
                "-c:v",
                "libvpx-vp9",
                "-i",
                path,
                "-vf",
                "alphaextract",
                "-fps_mode",
                "passthrough",
                "-threads",
                "1",
                "-f",
                "rawvideo",
                "-",
            ],
            stdout=subprocess.PIPE,
        ) as proc:
            good = True
            for _ in range(count):
                plane = proc.stdout.read(1024 * 576)
                if len(plane) != 1024 * 576 or plane[0] > 8 or not plane.strip(b"\0"):
                    good = False
            extra = proc.stdout.read(1)
            if extra:
                proc.kill()
            return good and not extra and proc.wait() == 0
    except (KeyError, ValueError, subprocess.CalledProcessError):
        return False


def export():
    jobs = plan()
    MEDIA.mkdir(parents=True, exist_ok=True)
    for name, frames, digest in jobs:
        count = len(frames)
        target = MEDIA / f"{name}.webm"
        if valid(target, count, digest):
            print("reuse", name, flush=True)
            continue
        print("encode", name, count, flush=True)
        with tempfile.TemporaryDirectory(dir=ROOT) as scratch:
            temp = Path(scratch) / target.name
            with subprocess.Popen(
                [
                    *FFMPEG,
                    "-y",
                    "-framerate",
                    str(FPS),
                    "-f",
                    "image2pipe",
                    "-c:v",
                    "png",
                    "-i",
                    "pipe:0",
                    "-frames:v",
                    str(count),
                    *ENCODE,
                    "-metadata",
                    f"SOURCE_SHA256={digest}",
                    temp,
                ],
                stdin=subprocess.PIPE,
            ) as proc:
                for frame in frames:
                    proc.stdin.write(frame.read_bytes())
                proc.stdin.close()
                if proc.wait() != 0:
                    raise ValueError(f"Encoder failed: {name}")
            if not valid(temp, count, digest):
                raise ValueError(f"Failed VP9/alpha verification: {name}")
            temp.replace(target)
    with tempfile.TemporaryDirectory(dir=ROOT) as scratch:
        temp = Path(scratch) / CONFIG.name
        temp.write_text(json.dumps(CONFIG_DATA, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
        temp.replace(CONFIG)
    print(f"{len(jobs)} verified clips: {PACK}")


if __name__ == "__main__":
    try:
        export()
    except (OSError, KeyError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(f"dsh_pack: {exc}")
