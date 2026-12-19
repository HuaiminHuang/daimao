"""Opt-in native album replay. See docs/gtk-checks.md."""

import ctypes as c
import json
import os
import resource
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(os.getenv("DAIMAO_GTK_ALBUM") == "1", "requires the full local album")
class AlbumTest(unittest.TestCase):
    def test_native_album(self):
        from PIL import Image

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            bridge = Path.home() / ".local/share/daimao/gtk"
            if bridge.is_dir():
                (base / "daimao").mkdir(mode=0o700)
                (base / "daimao/gtk").symlink_to(bridge)
            issues = []
            for scale in ("1", "2"):
                runtime = base / scale
                runtime.mkdir(mode=0o700)
                env = dict(
                    HOME=tmp,
                    XDG_DATA_HOME=tmp,
                    XDG_RUNTIME_DIR=str(runtime),
                    TMPDIR=tmp,
                    PATH=os.defpath,
                    LANG="C.UTF-8",
                    GDK_BACKEND="x11",
                    GDK_SCALE=scale,
                    NO_AT_BRIDGE="1",
                    GIO_USE_VFS="local",
                    GTK_USE_PORTAL="0",
                    GSETTINGS_BACKEND="memory",
                    NODE=shutil.which("node") or "node",
                )
                run = subprocess.run(
                    [
                        "xvfb-run",
                        "-a",
                        "-s",
                        "-screen 0 1600x1200x24 -nolisten tcp",
                        "dbus-run-session",
                        "--",
                        sys.executable,
                        "-IB",
                        "-c",
                        "import runpy, sys; runpy.run_path(sys.argv[1])['replay']()",
                        str(Path(__file__).resolve()),
                    ],
                    env=env,
                    cwd=ROOT,
                    text=True,
                    stderr=subprocess.PIPE,
                    timeout=85,
                )
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertNotRegex(run.stderr, "Traceback|CRITICAL|WARNING")
                issues.extend(json.loads((runtime / "labels.json").read_text()))
            if output := os.getenv("DAIMAO_GTK_SHEET"):
                sheet = Image.new("RGB", (1440, 6 * 308))
                for i in range(2):
                    with Image.open(base / str(i + 1) / "row.png") as row:
                        sheet.paste(row, (0, i * 924))
                with open(output, "xb") as stream:
                    sheet.save(stream, "PNG")
            if issues:
                self.fail("\n".join(issues))


def input_mask(xid, size):
    """Read ShapeInput in physical pixels from the server, independently of GDK."""
    from PIL import Image

    x = c.CDLL("libX11.so.6")
    ext = c.CDLL("libXext.so.6")
    x.XOpenDisplay.restype = c.c_void_p
    display = c.c_void_p(x.XOpenDisplay(None))
    if not display:
        raise RuntimeError("XOpenDisplay failed")
    ext.XShapeGetRectangles.restype = c.POINTER(c.c_short * 4)
    count, order = c.c_int(), c.c_int()
    rects = ext.XShapeGetRectangles(display, c.c_ulong(xid), 2, c.byref(count), c.byref(order))
    try:
        mask = Image.new("L", size)
        for i in range(count.value):
            left, top, width, height = rects[i]
            mask.paste(255, (left, top, left + width, top + height))
        return mask
    finally:
        x.XFree(rects)
        x.XCloseDisplay(display)


def replay():
    sys.path.insert(0, str(ROOT))
    import cairo  # pyright: ignore[reportMissingImports]
    from PIL import Image, ImageChops, ImageDraw, ImageGrab

    from daimao.assets import Album
    from daimao.desktop import LABEL, Companion, Gtk  # pyright: ignore[reportAttributeAccessIssue]
    from daimao.motion import Frame
    from daimao.release import LOCAL_ROOT

    case = unittest.TestCase()
    scale = int(os.environ["GDK_SCALE"])
    album = Album(LOCAL_ROOT)
    album.check()
    pet = Companion(album, "dsh")
    w = pet.window
    case.assertEqual(w.get_scale_factor(), scale)
    w.move(140, 160)
    subprocess.run(["xsetroot", "-solid", "#526377"], check=True)
    painted = []

    def current() -> Frame:
        frame = pet.frame
        if frame is None:
            case.fail("Companion did not prepare its first frame")
        return frame

    def paint(clock):
        if not painted or painted[-1][1:] != (pet.frame, pet.label, pet.size):
            painted.append((time.monotonic(), pet.frame, pet.label, pet.size))

    w.get_frame_clock().connect("after-paint", paint)

    def wait(check, timeout=5):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            Gtk.main_iteration_do(True)
            if painted and painted[-1][1:] == (pet.frame, pet.label, pet.size) and check():
                return
        case.fail(f"timeout: {pet.frame}, {pet.label}, {w.get_position()}")

    sheet = Image.new("RGB", (1440, 924), "#233147")
    draw = ImageDraw.Draw(sheet)
    samples = []
    issues = []

    def shot(clip, number, label):
        wait(lambda: current().clip == clip and current().number >= number and pet.label == label)
        frame = current()
        w.get_display().sync()
        x, y = w.get_position()
        width, height = w.get_size()
        box = (x, y, x + width, y + height)
        screen = ImageGrab.grab(tuple(v * scale for v in box), xdisplay=os.environ["DISPLAY"])
        mask = input_mask(w.get_window().get_xid(), screen.size)
        bounds = mask.getbbox()
        if bounds is None:
            case.fail(f"empty input mask at {frame}")
        case.assertGreaterEqual(bounds[1], LABEL * scale)
        body = (0, LABEL * scale, width * scale, height * scale)
        rgb = screen.crop(body)
        with Image.open(album.path(frame)) as raw:
            model = raw.resize(rgb.size)
        alpha = model.getchannel("A")
        solid = alpha.point([0] * 255 + [255])
        diff = ImageChops.difference(rgb, model.convert("RGB")).convert("L")
        case.assertLess(sum(ImageChops.multiply(diff, solid).histogram()[11:]), 50)
        silhouette = alpha.point([0] * 128 + [255] * 128)
        mismatch = ImageChops.difference(mask.crop(body), silhouette).histogram()[255]
        case.assertLess(mismatch, rgb.width**2 * 0.01)
        case.assertEqual(rgb.getpixel((0, 0)), (82, 99, 119))
        text = screen.crop((0, 0, width * scale, LABEL * scale)).convert("L")
        ink = text.point([0] * 181 + [255] * 75).getbbox()
        case.assertEqual(bool(ink), bool(label))
        if ink:
            offset = (ink[0] + ink[2] - text.width) / (2 * scale)
            black = sum(text.histogram()[:5]) / scale**2
            if abs(offset) > 3 or black > 50:
                issues.append(f"{scale}x {label}: text offset {offset:+.1f}px, black area {black:.0f}px²")
        bottom = bounds[3] / scale
        if clip in ("Idle", "Waiting"):
            case.assertAlmostEqual(bottom, pet.foot, delta=3)
        i = len(samples)
        left, top = i % 6 * 240, i // 6 * 308
        thumb = screen.resize((240, round(height * 240 / width)))
        sheet.paste(thumb, (left, top + 278 - thumb.height))
        draw.text((left + 10, top + 286), f"{scale}x   {width}px   {clip}   {frame.number:03}", fill="white")
        samples.append((clip, bottom, mismatch))

    def pointer(x, y, *actions):
        wx, wy = w.get_position()
        subprocess.run(
            ["xdotool", "mousemove", str((wx + x) * scale), str((wy + y) * scale), *actions],
            check=True,
            timeout=3,
        )

    def measure_idle():
        for loop in (1, 2):
            start = len(painted) - 1
            cpu = time.process_time()
            wait(lambda start=start: painted[-1][0] - painted[start][0] >= 5, timeout=8)
            elapsed = painted[-1][0] - painted[start][0]
            fps = (len(painted) - 1 - start) / elapsed
            case.assertEqual({row[1].clip for row in painted[start:]}, {"Idle"})
            case.assertLessEqual(pet.images.bytes, 96 * 1024 * 1024)
            print(
                f"{scale}x {pet.size}px Idle #{loop}: {fps:.2f} fps, "
                f"{(time.process_time() - cpu) / elapsed:.1%} of one CPU, "
                f"{pet.images.bytes / 2**20:.1f} MiB cache",
                flush=True,
            )
            case.assertAlmostEqual(fps, 30, delta=1.5)

    def check_detail():
        # Inspect Cairo's actual premultiplied image before the window mask.
        # Xvfb without a compositor reduces the outside contour to one bit.
        pixels = pet.size * scale
        for frame in (Frame("Idle", 1), Frame("Working", 10), Frame("Foxtail", 45)):
            surface, _ = pet.images.get(frame, pet.size, scale)
            canvas = cairo.ImageSurface(cairo.FORMAT_ARGB32, pixels, pixels)
            canvas.set_device_scale(scale, scale)
            painter = cairo.Context(canvas)
            painter.set_source_surface(surface)
            painter.paint()
            canvas.flush()
            order = "BGRA" if sys.byteorder == "little" else "ARGB"
            image = Image.frombytes("RGBA", (pixels, pixels), bytes(canvas.get_data()), "raw", order)
            box = image.getchannel("A").getbbox()
            with Image.open(album.path(frame)) as source:
                expected = source.getchannel("A").getbbox()
            if box is None or expected is None:
                case.fail(f"empty frame at {frame}: drawn={box}, source={expected}")
            for edge, ref in zip(box, expected):
                case.assertAlmostEqual(edge, ref * pixels / 768, delta=2)
            tile = image.crop(box)
            for axis in (tile, tile.transpose(Image.Transpose.TRANSPOSE)):
                width, height = axis.size
                data = axis.tobytes()
                stride = 4 * width
                repeats = sum(
                    data[i - stride : i] == data[i : i + stride] for i in range(stride, len(data), stride)
                )
                case.assertLess(repeats / (height - 1), .02, (frame, scale, pet.size, repeats))
        print(f"{scale}x {pet.size}px: native detail checked at {pixels} physical pixels", flush=True)

    wait(lambda: w.get_position() == (140, 160) and current().number > 1)
    measure_idle()
    shot("Idle", 1, "")
    anchor = pet.anchor()
    for size in (280, 320, 240):
        pet.resize(size)
        wait(lambda size=size: w.get_size()[0] == size)
        case.assertEqual(pet.anchor(), anchor)
        if size == 280:
            check_detail()
    pointer(12, 150, "mousedown", "1")
    before = len(painted)
    wait(lambda: len(painted) > before)
    case.assertIsNone(pet._press)
    subprocess.run(["xdotool", "mouseup", "1"], check=True)
    case.assertEqual(current().clip, "Idle")
    pointer(120, 150, "click", "1")
    shot("Pet", 10, "")
    pointer(120, 150, "mousedown", "1")
    pointer(180, 180)
    shot("Drag", 5, "")
    case.assertEqual(w.get_position(), (200, 190))
    subprocess.run(["xdotool", "mouseup", "1", "mousemove", "1", "1"], check=True)
    wait(lambda: current().clip == "Idle")

    js = """
        import {apply} from './adapters/dsh/index.js'
        import {createInterface} from 'node:readline'
        const handlers = {}, s = {id:'demo',header:{}}
        apply({on: (k,v) => handlers[k] = v})
        let seq = 0
        for await (const line of createInterface({input:process.stdin})) {
            const [type, callId='c', name] = line.split(' ')
            const data = {turn:0,callId,name,id:'a',message:{toolCallId:callId},reason:{kind:'completed'}}
            handlers['session/event'](s,{type,seq:seq++,data})
        }
    """
    with subprocess.Popen(
        [os.environ["NODE"], "--input-type=module", "-e", js], stdin=subprocess.PIPE, text=True
    ) as node:
        for event, clip, n, status in [
            ("turn/start", "Thinking", 10, "处理中"),
            ("tool/call", "Working", 8, "正在执行"),
            ("approval/asked", "Waiting", 20, "需要确认"),
            ("approval/decided", "Working", 23, "正在执行"),
            ("tool/result\nturn/end", "Done", 17, "本轮已完成"),
        ]:
            print(event, file=node.stdin, flush=True)
            shot(clip, n, "DSH · " + status)
            if clip == "Waiting":
                pointer(120, 19, "mousedown", "1")
                wait(lambda: current().number >= 24)
                case.assertIsNone(pet._press)
                subprocess.run(["xdotool", "mouseup", "1"], check=True)
    case.assertEqual(node.returncode, 0)
    pet.bind("codex")
    for hook, clip, n, status in [
        ("UserPromptSubmit", "Thinking", 12, "处理中"),
        ("PreToolUse", "Working", 6, "正在执行"),
        ("PermissionRequest", "Idle", 1, "可能需要确认"),
        ("Stop", "Idle", 1, "收尾中，结果未知"),
    ]:
        data = dict(session_id="demo", turn_id="t", tool_use_id="c", hook_event_name=hook)
        subprocess.run(
            [sys.executable, "-IB", "daimao/codex.py", "--daimao-codex-v1"],
            input=json.dumps(data),
            text=True,
            check=True,
            timeout=3,
        )
        shot(clip, n, "Codex · " + status)
    # Exercise the full 768 px source at 2x, with a request arriving mid-turnaround.
    pet.bind("dsh")
    anchor = pet.anchor()
    pet.resize(384)
    wait(lambda: w.get_size()[0] == 384 and pet.label == "")
    case.assertEqual(pet.anchor(), anchor)
    check_detail()
    measure_idle()
    shot("Idle", 1, "")
    pet.play("Side")
    shot("SideLook", 23, "")
    with subprocess.Popen(
        [os.environ["NODE"], "--input-type=module", "-e", js], stdin=subprocess.PIPE, text=True
    ) as node:
        print("turn/start\ntool/call", file=node.stdin, flush=True)
        wait(lambda: pet.label == "DSH · 正在执行")
        case.assertEqual(current().clip, "SideLook")
        wait(lambda: current().clip == "SideOut")
        shot("Working", 8, "DSH · 正在执行")
        print("tool/call q ask_user_question", file=node.stdin, flush=True)
        shot("Waiting", 14, "DSH · 等待回答")
        pointer(192, 220, "mousedown", "1")
        pointer(224, 250)
        shot("Drag", 5, "DSH · 等待回答")
        print("tool/result q", file=node.stdin, flush=True)
        wait(lambda: pet.label == "DSH · 正在执行")
        case.assertEqual(current().clip, "Drag")
        subprocess.run(["xdotool", "mouseup", "1", "mousemove", "1", "1"], check=True)
        shot("DragOut", 10, "DSH · 正在执行")
        wait(lambda: current().clip == "Working")
    case.assertEqual(node.returncode, 0)
    pet.close()
    print(
        f"{scale}x peak RSS {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.1f} MiB",
        "clip/bottom/shape delta:",
        samples,
    )
    sheet.save(Path(os.environ["XDG_RUNTIME_DIR"]) / "row.png")
    (Path(os.environ["XDG_RUNTIME_DIR"]) / "labels.json").write_text(json.dumps(issues))


if __name__ == "__main__":
    unittest.main()
