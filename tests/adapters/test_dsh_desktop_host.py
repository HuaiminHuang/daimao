"""Opt in with DAIMAO_DSH_DESKTOP_ROOT pointing to the prepared Linux source tree."""

import json
import os
import queue
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SOURCE = os.environ.get("DAIMAO_DSH_DESKTOP_ROOT", "")
REPO = Path(__file__).resolve().parents[2]
OBSERVE = """
const {app} = require('electron')
const fs = require('node:fs')
const probe = () => {
  if (!document.querySelector('[data-shell-overlay]')) return
  const pets = document.querySelectorAll('canvas[data-daimao]')
  if (pets.length !== 1) return { count: pets.length }
  const c = pets[0], rect = c.getBoundingClientRect()
  const bytes = c.getContext('2d').getImageData(0, 0, c.width, c.height).data
  let opaque = 0, clear = 0, sum = 0
  for (let i = 3; i < bytes.length; i += 4) {
    if (bytes[i] === 255) opaque++
    if (bytes[i] === 0) clear++
    sum += bytes[i] * i
  }
  const visible = rect.width >= 64 && rect.height >= 64 && rect.top >= 0 && rect.left >= 0
    && rect.bottom <= innerHeight && rect.right <= innerWidth && getComputedStyle(c).visibility === 'visible'
  const input = document.querySelector('[data-composer-input][contenteditable="true"]')
  const point = el => {
    const box = el?.getBoundingClientRect()
    return box?.width && [Math.round(screenX + box.x + box.width/2),
      Math.round(screenY + outerHeight - innerHeight + box.y + box.height/2)]
  }
  const blue = document.querySelector('[role="radio"][aria-label="Test blue"]:enabled')
  const send = [...document.querySelectorAll('button:enabled')].find(b => /^submit$/i.test(b.innerText.trim()))
  return { count: 1, action: c.dataset.daimao, clip: c.dataset.clip, visible, opaque, clear, sum,
    input: point(input), blue: point(blue), submit: point(send), selected: blue?.ariaChecked === 'true',
    draft: input?.contains(document.activeElement) && input.textContent.includes('Unsent draft'),
    answered: document.body.innerText.includes('Local response'),
    pass: getComputedStyle(c).pointerEvents === 'none'
      && document.elementFromPoint(rect.x+rect.width/2, rect.y+rect.height/2) !== c }
}
app.on('web-contents-created', (_, w) => {
  const timer = setInterval(async () => {
    if (w.isDestroyed()) return clearInterval(timer)
    try {
      const sample = await w.executeJavaScript(`(${probe})()`)
      if (!sample) return
      const proc = '/proc/' + w.getOSProcessId()
      const status = fs.readFileSync(proc + '/status', 'utf8')
      const argv = fs.readFileSync(proc + '/cmdline', 'utf8')
      sample.sandbox = /^Seccomp:\\s+2$/m.test(status) && /^NoNewPrivs:\\s+1$/m.test(status)
        && argv.includes('--type=renderer') && !argv.includes('--no-sandbox')
      fs.appendFileSync(process.env.XDG_RUNTIME_DIR + '/pixels', JSON.stringify(sample)+'\\n')
    } catch { /* The welcome renderer is destroyed as the workspace opens. */ }
  }, 160)
})
"""
HOST = """
import { existsSync, writeFileSync } from 'node:fs'
import { setTimeout } from 'node:timers/promises'
import { pathToFileURL } from 'node:url'
const src = pathToFileURL(process.env.APP + '/src/')
const { DesktopProjectManager } = await import(new URL('project-manager.ts', src))
const { DesktopHostProcess } = await import(new URL('host-process.ts', src))
const { resolveDesktopPaths } = await import(new URL('paths.ts', src))
const paths = resolveDesktopPaths()
const dsh = process.env.DSH_DESKTOP_DSH_DIR
await new DesktopProjectManager(paths, { dsh }).applyRelease()
const host = new DesktopHostProcess(process.execPath, dsh, paths.profile, {
  primaryRuntime: process.env.DSH_DESKTOP_PRIMARY_RUNTIME_DIR,
})
const ready = await host.start()
try {
  if (!ready.authenticationCookie || new URL(ready.url).hostname !== '127.0.0.1') {
    throw Error('unexpected Desktop handshake')
  }
  writeFileSync('/work/ready', '')
  while (!existsSync('/work/stop')) await setTimeout(50)
} finally { await host.stop(true) }
"""
PROBE = """
import { existsSync, writeFileSync } from 'node:fs'
import { setTimeout } from 'node:timers/promises'
export const inject = ['loader', 'sessions', 'sessionData']
export function apply(ctx) {
  ctx.loader.await().then(async () => {
    // Desktop only initializes a default workspace with zero existing sessions.
    while (process.env.ELECTRON && !existsSync(process.env.XDG_RUNTIME_DIR + '/composer')) await setTimeout(100)
    const data = await ctx.sessionData.create('desktop-smoke')
    const s = ctx.sessions.prepare(data, { mode: 'create' })
    const detach = ctx.sessions.enter(s)
    try {
      ctx.sessions.announce(s)
      writeFileSync(process.env.XDG_RUNTIME_DIR + '/host', String(process.pid))
      s.append('turn/start', { turn: 1 })
      s.append('step/start', { turn: 1, step: 1 })
      s.append('step/end', { turn: 1, step: 1 })
      s.append('turn/end', { turn: 1, reason: { kind: 'completed' } })
    } finally { detach(); await data.close() }
  })
}
"""


@unittest.skipUnless(SOURCE, "set DAIMAO_DSH_DESKTOP_ROOT for native Desktop acceptance")
class DesktopTest(unittest.TestCase):
    def test_host(self):
        self.run_desktop(False)

    @unittest.skipUnless(os.environ.get("DAIMAO_DSH_DESKTOP_GUI") == "1", "opt in to Electron")
    def test_gui(self):
        self.run_desktop(True)

    def run_desktop(self, gui):
        base = Path(SOURCE).resolve(strict=True)
        build = base / ".dsh-build/linux-check"
        if gui:
            return self.gui_session(base, build)
        # Development runtime links use absolute paths. Expose only the build inputs.
        mounts = []
        for path in (
            base / "apps",
            base / "packages",
            base / "native",
            base / "vendor",
            base / "node_modules",
            base / "package.json",
            build / "desktop-project",
            build / "primary-runtime",
            build / "toolchain/node_modules",
        ):
            mounts.extend(["--ro-bind", str(path), str(path)])
        result = subprocess.run(
            [
                "bwrap",
                "--unshare-all",
                "--die-with-parent",
                "--new-session",
                "--ro-bind",
                "/usr",
                "/usr",
                "--symlink",
                "usr/bin",
                "/bin",
                "--symlink",
                "usr/lib",
                "/lib",
                "--symlink",
                "usr/lib64",
                "/lib64",
                "--ro-bind",
                "/etc/fonts",
                "/etc/fonts",
                "--symlink",
                str(Path("/usr/bin/awk").resolve()),
                "/etc/alternatives/awk",
                "--proc",
                "/proc",
                "--dev",
                "/dev",
                "--tmpfs",
                "/tmp",
                "--dir",
                "/tmp/.X11-unix",
                "--tmpfs",
                "/work",
                "--chdir",
                "/work",
                *mounts,
                "--ro-bind",
                str(Path(__file__).resolve()),
                "/src/tests/adapters/test.py",
                "--ro-bind",
                str(REPO / "adapters/dsh"),
                "/observer",
                "python3",
                "-IB",
                "-c",
                f"import runpy; runpy.run_path('/src/tests/adapters/test.py')['check']({gui})",
            ],
            env=dict(
                PATH="/usr/bin:/bin",
                HOME="/work/home",
                SHELL="/bin/bash",
                __EGL_VENDOR_LIBRARY_FILENAMES="/usr/share/glvnd/egl_vendor.d/50_mesa.json",
                XDG_RUNTIME_DIR="/work/run",
                DSH_HOME="/work/home/.dsh",
                DSH_DESKTOP_DSH_DIR=str(build / "desktop-project"),
                DSH_DESKTOP_PRIMARY_RUNTIME_DIR=str(build / "primary-runtime"),
                DSH_DESKTOP_OPEN_DEVTOOLS="0",
                DSH_TELEMETRY_DISABLED="1",
                DSH_DESKTOP_USER_DATA_DIR="/work/userData",
                APP=str(base / "apps/desktop"),
            ),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=45,
        )
        self.assertEqual(result.returncode, 0, result.stderr[-2500:])

    def gui_session(self, base, build):
        # Chromium's SUID sandbox needs the real root-owned helper. A nested
        # user namespace maps its owner to nobody. Never disable the sandbox.
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            home = root / "home"
            (root / "run").mkdir(mode=0o700)
            (root / "observe.cjs").write_text(OBSERVE)
            (home / ".dsh/profiles/web").mkdir(parents=True)
            (home / "Documents").mkdir()
            (home / ".config").mkdir()
            (home / ".config/user-dirs.dirs").write_text('XDG_DOCUMENTS_DIR="$HOME/Documents"\n')
            dist = base / "apps/desktop/node_modules/electron/dist"
            runtime = root / "electron"
            runtime.mkdir()
            for path in dist.iterdir():
                if path.name == "electron":
                    shutil.copy2(path, runtime / path.name)
                elif path.name != "chrome-sandbox":
                    (runtime / path.name).symlink_to(path.resolve())
            env = dict(
                PATH="/usr/bin:/bin",
                HOME=str(home),
                SHELL="/bin/bash",
                LANG="C.UTF-8",
                TMPDIR=temp,
                XDG_RUNTIME_DIR=str(root / "run"),
                DSH_HOME=str(home / ".dsh"),
                DSH_AGENTS_HOME=str(home / ".agents"),
                DSH_DESKTOP_DSH_DIR=str(build / "desktop-project"),
                DSH_DESKTOP_PRIMARY_RUNTIME_DIR=str(build / "primary-runtime"),
                DSH_DESKTOP_OPEN_DEVTOOLS="0",
                DSH_TELEMETRY_DISABLED="1",
                DSH_DESKTOP_USER_DATA_DIR=str(root / "userData"),
                CHROME_DEVEL_SANDBOX=os.getenv("CHROME_DEVEL_SANDBOX", "/opt/google/chrome/chrome-sandbox"),
                APP=str(base / "apps/desktop"),
                OBSERVER=str(REPO / "adapters/dsh"),
                ELECTRON=str(runtime / "electron"),
                NO_AT_BRIDGE="1",
                HTTP_PROXY="http://127.0.0.1:1",
                HTTPS_PROXY="http://127.0.0.1:1",
                NO_PROXY="localhost,127.0.0.1",
                NODE_USE_ENV_PROXY="1",
            )
            if os.getenv("DAIMAO_GUI_PROOF"):
                env["DAIMAO_GUI_PROOF"] = os.environ["DAIMAO_GUI_PROOF"]
            subprocess.run(
                [REPO / "bin/daimao", "install", "dsh-ui", "--dsh-home", home / ".dsh"],
                env=env, cwd=root, capture_output=True, check=True,
            )
            result = subprocess.run(
                [
                    "prlimit",
                    "--core=0",
                    "xvfb-run",
                    "-a",
                    "-s",
                    "-screen 0 1512x1000x24 -nolisten tcp",
                    "dbus-run-session",
                    "--",
                    sys.executable,
                    "-IB",
                    "-c",
                    "import runpy,sys;runpy.run_path(sys.argv[1])['check'](True)",
                    Path(__file__).resolve(),
                ],
                env=env,
                cwd=root,
                stdin=subprocess.DEVNULL,
                text=True,
                capture_output=True,
                timeout=75,
            )
            self.assertEqual(result.returncode, 0, re.sub(r"https?://\S+", "[URL]", result.stderr[-2400:]))


class ProviderServer(ThreadingHTTPServer):
    def __init__(self):
        super().__init__(("127.0.0.1", 0), LocalProvider)
        self.pending = queue.Queue()
        self.replies = queue.Queue()
        self.paused = threading.Event()
        self.release = threading.Event()


class LocalProvider(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_GET(self):
        if self.path != "/hold":
            return self.send_error(404)
        assert isinstance(self.server, ProviderServer)
        self.server.paused.set()
        if not self.server.release.wait(25):
            return self.send_error(504)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            return self.send_error(404)
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if request["model"] != "local-chat" or self.headers.get("Authorization") != "Bearer fixture":
            return self.send_error(401)
        delta = {"role": "assistant", "content": "Local title"}
        reason = "stop"
        if request.get("tools"):
            assert isinstance(self.server, ProviderServer)
            self.server.pending.put(request["messages"])
            try:
                name, args = self.server.replies.get(timeout=25)
            except queue.Empty:
                return self.send_error(504)
            if name:
                reason = "tool_calls"
                delta = {"role": "assistant", "tool_calls": [
                    {"index": 0, "id": f"test-{name}", "type": "function",
                     "function": {"name": name, "arguments": json.dumps(args)}},
                ]}
            else:
                delta["content"] = "Local response"
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for part, stop in [(delta, None), ({}, reason)]:
            event = {"choices": [{"index": 0, "delta": part, "finish_reason": stop}]}
            self.wfile.write(f"data: {json.dumps(event)}\n\n".encode())
        self.wfile.write(b"data: [DONE]\n\n")


def fixture(profile, port):
    """A custom route and credential in a private, disposable Harness home."""
    home = profile.parent.parent
    (home / ".credentials.yaml").write_text("version: 1\nrefs:\n  LOCAL_API_KEY: fixture\n")
    (home / "cordis.patch.yml").write_text(json.dumps([
        {"id": "llm-pi-ai", "config": {"providers": {"local-gateway": {
            "apiKeyEnv": "LOCAL_API_KEY", "api": "openai-completions",
            "baseURL": f"http://127.0.0.1:{port}/v1",
            "compat": {"thinkingFormat": "deepseek", "maxTokensField": "max_tokens",
                       "supportsStore": False, "supportsDeveloperRole": False, "supportsStrictMode": False,
                       "requiresReasoningContentOnAssistantMessages": True},
            "models": [{"id": "local-chat", "input": ["text"], "contextWindow": 131072, "maxTokens": 8192,
                        "reasoningEfforts": {"off": None, "high": "high"}}],
        }}}},
        {"id": "agent-default-model",
         "config": {"model": "local-chat", "provider": "local-gateway", "reasoningEffort": "off"}},
    ]))
    shutil.copyfile(Path(__file__).with_name("dsh-pause.mjs"), profile / "pause.mjs")
    return {"id": "pause", "name": "./pause.mjs", "config": {"port": port}}


def visible_pet(sample, action):
    return (sample.get("visible") and sample["sandbox"] and sample["pass"]
            and sample["opaque"] > 1000 and sample["clear"] > 1000
            and sample["action"] == action and sample.get("clip") == action.title())


def click(point):
    subprocess.run(["xdotool", "mousemove", *map(str, point), "click", "1"], check=True)


def type_text(sample, text):
    assert sample.get("input"), "no default workspace composer"
    click(sample["input"])
    subprocess.run(["xdotool", "type", text], check=True)


def check_turn(child, provider, listener, initial, dest, deadline):
    from PIL import ImageGrab

    type_text(initial, "Offline test")
    subprocess.run(["xdotool", "key", "Return"], check=True)

    def wait(stage, *required, proof=None):
        sample = initial
        while child.poll() is None and time.monotonic() < deadline:
            time.sleep(0.12)
            sample = json.loads(Path("run/pixels").read_text().splitlines()[-1])
            if visible_pet(sample, stage) and all(sample.get(key) for key in required):
                if dest and proof:
                    path = Path(dest)
                    target = path.with_stem(f"{path.stem}-{proof}") if proof != "idle" else path
                    ImageGrab.grab(xdisplay=os.environ["DISPLAY"]).save(target)
                return sample
        raise AssertionError(f"waiting for {stage} {required}: {sample}")

    wait("thinking", proof="thinking")
    provider.pending.get(timeout=6)
    provider.replies.put(("fixture_pause", {}))
    wait("working", proof="working")
    assert provider.paused.wait(4)
    provider.release.set()
    provider.pending.get(timeout=6)
    provider.replies.put(("ask_user_question", {"questions": [
        {"id": "color", "question": "Select a test color",
         "options": [{"label": "Test blue"}, {"label": "Test red"}]},
    ]}))
    click(wait("waiting", "blue", proof="waiting")["blue"])
    click(wait("waiting", "selected", "submit")["submit"])
    wait("thinking", proof="resume")
    messages = provider.pending.get(timeout=6)
    assert any(m["role"] == "tool" and "Test blue" in str(m["content"]) for m in messages)
    provider.replies.put((None, None))
    wait("done", proof="done")
    type_text(wait("idle", "answered", "input"), "Unsent draft")
    wait("idle", "draft", "answered", proof="idle")

    frames = []
    for event in ("start", "thinking", "tool_start", "tool_end", "thinking",
                  "question_start", "question_end", "thinking", "completed"):
        conn, _ = listener.accept()
        with conn, conn.makefile() as stream:
            frame = json.load(stream)
        assert frame["source"] == "dsh" and frame["event"] == event, (event, frame["event"])
        assert frame["session"] != "desktop-smoke"
        frames.append(frame)
    assert len({(f["session"], f["turn"]) for f in frames}) == 1
    assert all(a["seq"] < b["seq"] for a, b in zip(frames, frames[1:]))
    assert frames[2]["id"] == frames[3]["id"] != frames[5]["id"] == frames[6]["id"]


def check(gui):
    profile = Path("home/.dsh/profiles/desktop")
    os.umask(0o077)
    profile.mkdir(parents=True)
    shutil.copytree(os.getenv("OBSERVER", "/observer"), profile / "dsh-plugin-daimao")
    (profile / "probe.mjs").write_text(PROBE)
    entries = [
        {"id": "daimao-observer", "name": "./dsh-plugin-daimao/index.js"},
        {"id": "offline-test", "name": "./probe.mjs"},
    ]
    if gui:
        ui = "dsh-plugin-daimao-ui"
        (profile.parent / "web" / ui).rename(profile / ui)
        entries.append({"id": "daimao-ui", "name": "./dsh-plugin-daimao-ui/index.js"})
    Path("run").mkdir(mode=0o700, exist_ok=True)
    Path("run/daimao").mkdir(mode=0o700)
    app = Path(os.environ["APP"])
    with socket.socket(socket.AF_UNIX) as listener:
        listener.bind("run/daimao/events.sock")
        Path("run/daimao/events.sock").chmod(0o600)
        listener.listen()
        listener.settimeout(0.25)
        node = Path(os.environ["DSH_DESKTOP_PRIMARY_RUNTIME_DIR"]) / "dependencies/node/bin/node"
        Path("parent.mjs").write_text(HOST)
        provider = ProviderServer() if gui else None
        if provider is not None:
            entries.append(fixture(profile, provider.server_port))
            threading.Thread(target=provider.serve_forever, daemon=True).start()
        (profile / "cordis.patch.yml").write_text(json.dumps([{"insert": entries}]))
        child = subprocess.Popen(
            [
                os.environ["ELECTRON"],
                "--enable-sandbox",
                "--disable-gpu",
                "--disable-background-networking",
                "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1",
                "--proxy-server=http://127.0.0.1:1",
                "--user-data-dir=" + os.environ["DSH_DESKTOP_USER_DATA_DIR"],
                "--require",
                str(Path("observe.cjs").resolve()),
                app,
            ]
            if gui
            else [node, "--experimental-transform-types", "parent.mjs"],
            stdout=subprocess.DEVNULL,
        )
        frames = []
        try:
            deadline = time.monotonic() + (45 if gui else 25)

            def check_probe():
                while child.poll() is None and time.monotonic() < deadline:
                    try:
                        conn, _ = listener.accept()
                    except TimeoutError:
                        continue
                    with conn, conn.makefile() as stream:
                        frames.append(json.load(stream))
                    if len(frames) >= 4:
                        break
                common = dict(source="dsh", session="desktop-smoke")
                assert frames == [
                    dict(common, seq=0, turn="1", event="start"),
                    dict(common, seq=1, turn="1", event="thinking"),
                    dict(common, seq=3, turn="1", event="completed"),
                    dict(common, seq=4, event="session_end"),
                ], "missing or unexpected observer frames"
                proc = Path("/proc") / str(int(Path("run/host").read_text()))
                assert (proc / "exe").samefile(node)
                assert b"dsh-desktop-host/lib/index.js" in (proc / "cmdline").read_bytes()
                assert f"PPid:\t{child.pid}" in (proc / "status").read_text().splitlines()

            if provider is None:
                check_probe()
            else:
                from PIL import ImageGrab

                stage = 0
                previous = None
                pixels = Path("run/pixels")
                samples = []
                while child.poll() is None and time.monotonic() < deadline:
                    screen = ImageGrab.grab(xdisplay=os.environ["DISPLAY"])
                    if screen.getcolors(128) is None and (bounds := screen.getbbox()):
                        x, y, right, bottom = bounds
                        if dest := os.getenv("DAIMAO_GUI_PROOF"):
                            screen.save(dest)
                        if right-x == 600 and bottom-y == 728:
                            # On an empty profile the official "Set up later"
                            # button is on the Add API Key page. No sign-in.
                            region = screen.crop((x+190, bottom-190, x+410, bottom-40)).tobytes()
                            if stage < 2 and region != previous:
                                previous = region
                                subprocess.run(["xdotool", "mousemove", str(x+300), str(bottom-104),
                                                "click", "1"], check=True)
                                stage += 1
                        elif right-x > 860:
                            if pixels.exists():
                                samples = [json.loads(s) for s in pixels.read_text().splitlines()]
                                visible = [s for s in samples if visible_pet(s, "idle")]
                                if (len(visible) > 4 and visible[-1].get("input")
                                        and len({s["sum"] for s in visible[1:]}) > 1):
                                    break
                    time.sleep(0.3)
                else:
                    raise AssertionError(f"no animated pet in Desktop, step {stage}: {samples[-2:]}")
                Path("run/composer").touch()
                check_probe()
                check_turn(child, provider, listener, visible[-1], dest, deadline)
        finally:
            if provider is not None:
                child.terminate()
                provider.release.set()
                provider.shutdown()
                provider.server_close()
            else:
                Path("stop").touch()
            status = child.wait(timeout=8)
        if not gui:
            assert status == 0 and Path("ready").exists()


if __name__ == "__main__":
    unittest.main()
