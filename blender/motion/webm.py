"""Export manifest clips at native resolution. Example: webm.py --takes Idle Look"""

import argparse
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from daimao.release import LOCAL_ROOT

ROOT = Path(os.getenv("DAIMAO_ASSETS") or LOCAL_ROOT)
FPS = 30
REPORT = ROOT / "webm-check.json"
SIZE = (768, 768)
FFMPEG = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-filter_threads", "1"]
ENCODE = [
    "-f",
    "rawvideo",
    "-pix_fmt",
    "rgba",
    "-s",
    "768x768",
    "-framerate",
    str(FPS),
    "-i",
    "-",
    "-c:v",
    "libvpx-vp9",
    "-pix_fmt",
    "yuva420p",
    "-threads",
    "4",
    "-row-mt",
    "1",
    "-deadline",
    "good",
    "-cpu-used",
    "3",
    "-b:v",
    "0",
    "-auto-alt-ref",
    "0",
]


def union(boxes):
    valid = [b for b in boxes if b]
    if valid:
        x, y, r, b = zip(*valid)
        return [min(x), min(y), max(r), max(b)]


def inspect_sources(pngs, result):
    planes = []
    for i, png in enumerate(pngs, 1):
        result["source_boxes"].append(None)
        try:
            if png is None:
                continue
            with Image.open(io.BytesIO(png)) as frame:
                if frame.format != "PNG" or frame.size != SIZE or frame.mode != "RGBA":
                    raise ValueError("Expected 768x768 RGBA PNG")
                alpha = frame.getchannel("A")
        except (ValueError, OSError, SyntaxError) as exc:
            result["issues"].append({"frame": i, "code": "invalid_png", "detail": str(exc)})
            continue
        planes.append(alpha)
        box = alpha.getbbox()
        result["source_boxes"][-1] = box
        if not box:
            result["issues"].append({"frame": i, "code": "empty"})
        elif alpha.getextrema()[0] > 0:
            result["issues"].append({"frame": i, "code": "opaque_background"})
        elif 0 in box[:2] or 768 in box[2:]:
            result["issues"].append({"frame": i, "code": "edge"})
    result["source_bbox"] = union(result["source_boxes"])
    return planes


def encode(path, pngs, *, lossless=False):
    quality = ["-lossless", "1"] if lossless else ["-crf", "15"]
    with subprocess.Popen([*FFMPEG, "-y", *ENCODE, *quality, path], stdin=subprocess.PIPE) as proc:
        for png in pngs:
            with Image.open(io.BytesIO(png)) as im:
                # PNG and WebM use straight alpha. Pillow resamples RGBA in premultiplied
                # space; extend only hidden RGB for 4:2:0, keeping every visible pixel.
                small = im.resize((384, 384), Image.Resampling.BILINEAR)
                fill = small.resize(SIZE, Image.Resampling.NEAREST)
                fill.putalpha(0)
                im.paste(fill, mask=im.getchannel("A").point(lambda a: 0 if a else 255))
                proc.stdin.write(im.tobytes())
        proc.stdin.close()
        if proc.wait():
            raise ValueError("VP9 encoding failed")


def verify(path, planes):
    boxes, issues = [], []
    args = [
        *FFMPEG,
        "-threads",
        "2",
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
    ]
    # Ignore low-level ringing for decoded bounds and compare actual alpha everywhere.
    threshold = [0] * 16 + [255] * 240
    with subprocess.Popen(args, stdout=subprocess.PIPE) as proc:
        while data := proc.stdout.read(768 * 768):
            i = len(boxes) + 1
            if len(data) != 768 * 768:
                issues.append({"frame": i, "code": "partial_plane"})
                break
            alpha = Image.frombytes("L", SIZE, data)
            box = alpha.point(threshold).getbbox()
            boxes.append(box)
            if i > len(planes):
                continue
            src = planes[i - 1]
            expected = src.point(threshold).getbbox()
            error = ImageChops.difference(src, alpha).getextrema()[1]
            if not box or alpha.getextrema()[0] > 8 or error > 48:
                issues.append({"frame": i, "code": "alpha_mismatch", "max_error": error})
            elif expected and abs(box[3] - expected[3]) > 2:
                issues.append({"frame": i, "code": "footline", "expected_bottom": expected[3]})
        if proc.wait():
            issues.append({"code": "decode_failed"})
    if len(boxes) != len(planes):
        issues.append({"code": "decoded_frame_count", "actual": len(boxes)})
    return dict(decoded_frames=len(boxes), decoded_boxes=boxes, decoded_bbox=union(boxes), issues=issues)


def export(name, count, previous, result):
    path = ROOT / "webm" / f"{name}.webm"
    digest = hashlib.sha256(Path(__file__).read_bytes())
    pngs = []
    for i in range(1, count + 1):
        try:
            png = (ROOT / "frames" / name / f"{i:04}.png").read_bytes()
            digest.update(png)
            pngs.append(png)
        except OSError as exc:
            pngs.append(None)
            result["issues"].append({"frame": i, "code": "read_error", "detail": str(exc)})
    planes = inspect_sources(pngs, result)
    if result["issues"]:
        return
    result["input_sha256"] = digest.hexdigest()
    if (
        previous.get("input_sha256") == digest.hexdigest()
        and path.is_file()
        and previous.get("webm_sha256") == hashlib.sha256(path.read_bytes()).hexdigest()
    ):
        checked = verify(path, planes)
        if not checked["issues"]:
            result.update(checked, reused=True, lossless=previous.get("lossless") is True,
                          webm_sha256=previous["webm_sha256"])
            return
    with tempfile.TemporaryDirectory(dir=path.parent) as scratch:
        temp = Path(scratch) / path.name
        encode(temp, pngs)
        result.update(verify(temp, planes), lossless=False)
        # VP9 quantisation can erase a faint droplet below a prop. Retry only
        # that clip and require the same full-frame checks before replacing it.
        if result["issues"] and all(i["code"] in ("footline", "alpha_mismatch") for i in result["issues"]):
            encode(temp, pngs, lossless=True)
            result.update(verify(temp, planes), lossless=True)
        if not result["issues"]:
            result["webm_sha256"] = hashlib.sha256(temp.read_bytes()).hexdigest()
            temp.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--takes", nargs="+", help="Clip names separated by spaces or commas")
    args = parser.parse_args()
    data = json.loads((ROOT / "manifest.json").read_text())
    clips = {c["name"]: c["frames"] for c in data["clips"]}
    if data["fps"] != FPS or len(clips) != len(data["clips"]) or not clips:
        parser.error(f"Expected unique clips at {FPS} fps")
    selected = set(",".join(args.takes).split(",")) if args.takes else set(clips)
    if selected - clips.keys():
        parser.error(f"Unknown takes: {sorted(selected - clips.keys())}")
    for name, count in clips.items():
        if not name or Path(name).name != name or name == ".." or type(count) is not int or count < 1:
            parser.error(f"Invalid clip: {name}")
    if (ROOT / "webm").is_symlink() or REPORT.is_symlink():
        parser.error("Refusing redirected WebM output")
    (ROOT / "webm").mkdir(exist_ok=True)
    try:
        saved = json.loads(REPORT.read_text())
        old = saved["clips"] if saved["fps"] == FPS else {}
    except (OSError, ValueError, KeyError, TypeError):
        old = {}
    # Keep the last verified hashes for unprocessed takes across interruptions.
    if not isinstance(old, dict):
        old = {}
    records = {n: old[n] for n in clips if isinstance(old.get(n), dict) and old[n].get("frames") == clips[n]}
    report = dict(
        fps=FPS, size=SIZE, decoded_bbox_alpha_min=16, clips=records, selected=sorted(selected), completed=[]
    )
    failed = False
    for name, count in clips.items():
        if name not in selected:
            continue
        result = dict(
            frames=count, source_boxes=[], decoded_frames=0, decoded_bbox=None, reused=False, issues=[]
        )
        try:
            export(name, count, records.get(name, {}), result)
        except (ValueError, OSError) as exc:
            result["issues"].append({"code": "export_failed", "detail": str(exc)})
        records[name] = result
        report["completed"].append(name)
        with tempfile.TemporaryDirectory(dir=ROOT) as scratch:
            temp = Path(scratch) / REPORT.name
            temp.write_text(json.dumps(report, ensure_ascii=False) + "\n")
            temp.replace(REPORT)
        if result["issues"]:
            failed = True
            print(name, result["issues"], file=sys.stderr, flush=True)
        else:
            print("reuse" if result["reused"] else "encoded", name, count, flush=True)
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
