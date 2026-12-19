"""Run with python3 -B host_smoke.py PACK_DIRECTORY on the prepared Linux host.

Uses $DAIMAO_PET_HOST/{node_modules/dsh-pet,electron/electron}.
elapsed: seconds from the API request to a fully visible sample (100 ms polling).
frames/dropped: Chromium playback counters at that sample. alpha: screenshot
alpha range for the video rectangle. sourceAlpha: decoded first-frame range.
Recovery uses DELETE /work-status. No user DSH profile is needed.
--cadence adds a screenshot-free playback pass after warm-up.
"""

import argparse
import json
import math
import os
import shlex
import shutil
import signal
import socket
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(os.environ["DAIMAO_PET_HOST"]).resolve()
PACKAGE = ROOT / "node_modules/dsh-pet"
FPS = 30

# Electron's main-process --require hook observes the upstream renderer without
# opening a DevTools server. Read the decoded pixels, not the WebM alpha tag.
OBSERVER = r"""
const {app} = require('electron')
app.enableSandbox()
const fs = require('node:fs')
const drain = () => {
  if (window.petFrames) return window.petFrames.splice(0)
  const queue = window.petFrames = []
  document.querySelectorAll('video.pet-video').forEach((v, slot) => {
    function frame(now, m) {
      v.requestVideoFrameCallback(frame)
      if (document.hidden || !v.matches('.is-front') || !v.currentSrc || v.readyState < 2) return
      const opacity = +getComputedStyle(v).opacity
      const path = new URL(v.currentSrc).pathname
      if (!opacity || !path.includes('/thumb/daimao/')) return
      const q = v.getVideoPlaybackQuality()
      queue.push({slot, file:decodeURIComponent(path.split('/').pop()), opacity,
        at:performance.timeOrigin + m.expectedDisplayTime, media:m.mediaTime,
        duration:v.duration, presented:m.presentedFrames,
        total:q.totalVideoFrames, dropped:q.droppedVideoFrames})
    }
    v.requestVideoFrameCallback(frame)
  })
  return []
}
const probe = () => {
  const results = []
  for (const v of document.querySelectorAll('video.is-front')) {
    if (v.paused || v.readyState < 2 || !v.currentSrc || +getComputedStyle(v).opacity < 1) continue
    const {x,y,width,height} = v.getBoundingClientRect()
    const rect = {x:Math.round(x),y:Math.round(y),width:Math.round(width),height:Math.round(height)}
    const q = v.getVideoPlaybackQuality()
    const path = new URL(v.currentSrc).pathname
    if (!path.includes('/thumb/daimao/')) continue
    results.push({file:decodeURIComponent(path.split('/').pop()), rect,
      frames:q.totalVideoFrames, dropped:q.droppedVideoFrames, time:v.currentTime})
  }
  return results
}
app.on('web-contents-created', (_, w) => {
  w.once('did-finish-load', () => {
    const timer = setInterval(async () => {
      if (w.isDestroyed()) return clearInterval(timer)
      try {
        const measuring = fs.existsSync(process.env.HOME+'/measure')
        const videos = await w.executeJavaScript(`(${measuring ? drain : probe})()`)
        if (measuring && !videos.length) return
        for (const video of videos) {
          if (measuring) break
          const pixels = (await w.capturePage(video.rect)).toBitmap()
          delete video.rect
          let lo = 255, hi = 0
          for (let i=3; i<pixels.length; i+=4) {
            lo = Math.min(lo,pixels[i]); hi = Math.max(hi,pixels[i])
          }
          video.alpha = [lo,hi]
        }
        const pid = w.getOSProcessId()
        const status = fs.readFileSync(`/proc/${pid}/status`, 'utf8')
        const argv = fs.readFileSync(`/proc/${pid}/cmdline`, 'utf8')
        const sandboxed = /^Seccomp:\s+2$/m.test(status) && /^NoNewPrivs:\s+1$/m.test(status)
          && !argv.includes('--no-sandbox') && argv.includes('--type=renderer')
        fs.appendFileSync(process.env.HOME+(measuring ? '/frames' : '/samples'), JSON.stringify({
          videos, sandboxed, electron:process.versions.electron
        })+'\n')
      } catch(e) { clearInterval(timer) }
    }, 100)
  })
})
"""


def stage(folder, home):
    config = folder / "daimao-config.json"
    assets = folder / "daimao-animation"
    if config.is_symlink() or assets.is_symlink() or not assets.is_dir():
        raise ValueError("Expected regular daimao-config.json and daimao-animation/")
    data = json.loads(config.read_text())
    pet = next(p for p in data["pets"] if p.get("display", "both") in ("desktop", "both"))
    if not pet.get("workStatusEnabled", True):
        raise ValueError("workStatusEnabled disabled")
    target = home / "dsh-pet/pet"
    target.mkdir(parents=True)
    shutil.copyfile(config, target / config.name)
    (target / assets.name).mkdir()
    for clip in assets.glob("*.webm"):
        if clip.is_symlink() or not clip.is_file():
            raise ValueError(clip)
        shutil.copyfile(clip, target / assets.name / clip.name)
    (target.parent / "main-config.jsonc").write_text(
        json.dumps({"pets": [{"id": "main", "name": "Main", "display": "none", "balanceEnabled": False}]})
    )
    return pet["id"], data["animations"]


def environment(home):
    return dict(
        PATH="/usr/bin:/bin",
        HOME=str(home),
        TMPDIR=str(home),
        DSH_HOME=str(home),
        XDG_RUNTIME_DIR=str(home),
        LANG="C.UTF-8",
        DSH_PET_GPU_SANDBOX="1",
        DSH_PET_ELECTRON_PATH=str(home / "launch"),
        DBUS_SESSION_BUS_ADDRESS=f"unix:path={home}/no-bus",
        CHROME_DEVEL_SANDBOX="/opt/google/chrome/chrome-sandbox",
    )


def check_source(home, file):
    clip = home / "dsh-pet/pet/daimao-animation" / file
    probe = json.loads(subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=codec_name,r_frame_rate,time_base:packet=pts:format=duration",
            "-of",
            "json",
            clip,
        ],
        text=True,
        cwd=home,
        env=environment(home),
        timeout=10,
    ))
    stream, = probe["streams"]
    count = len(probe["packets"])
    if (stream["codec_name"] != "vp9" or stream["r_frame_rate"] != f"{FPS}/1"
            or stream["time_base"] != "1/1000" or not count
            or any(p["pts"] != round(i*1000/FPS) for i, p in enumerate(probe["packets"]))
            or abs(float(probe["format"]["duration"]) - count/FPS) > .001):
        raise ValueError(f"{file}: expected VP9 at {FPS} fps")
    alpha = subprocess.check_output(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-c:v",
            "libvpx-vp9",
            "-i",
            clip,
            "-frames:v",
            "1",
            "-vf",
            "alphaextract",
            "-f",
            "rawvideo",
            "-",
        ],
        cwd=home,
        env=environment(home),
        timeout=10,
    )
    if min(alpha) >= 10:
        raise ValueError(f"{file}: opaque first frame")
    return dict(codec=stream["codec_name"], fps=FPS, sourceFrames=count, sourceAlpha=[min(alpha), max(alpha)])


def intervals(frames):
    gaps = sorted(b["at"] - a["at"] for a, b in zip(frames, frames[1:]))
    first, last = frames[0], frames[-1]
    return {
        "frames": len(frames),
        "fps": round(len(gaps) * 1000 / (last["at"] - first["at"]), 2),
        "spanMs": round(last["at"] - first["at"], 2),
        "p95Ms": round(gaps[math.ceil(len(gaps) * .95) - 1], 2),
        "maxMs": round(gaps[-1], 2),
        "totalDelta": last["total"] - first["total"],
        "dropped": last["dropped"] - first["dropped"],
        "missedCallbacks": last["presented"] - first["presented"] - len(gaps),
        "loopGapsMs": [round(b["at"] - a["at"], 2)
                       for a, b in zip(frames, frames[1:]) if b["media"] < a["media"]],
    }


def cadence(home, api, names, sources):
    segments = []
    previous = None
    with (home / "frames").open("w+") as stream:
        (home / "measure").touch()
        for state in ("idle", "working", "waiting", "success", "idle"):
            expected = names[state]
            files = {n + ".webm" for n in ([expected] if isinstance(expected, str) else expected)}
            # Observe two full cycles after fade-in, including both loop boundaries.
            target = 0
            if state in ("working", "waiting"):
                target = 2000 * sources[expected + ".webm"]["sourceFrames"] / FPS
            request = time.time_ns() / 1e6
            if state != "idle":
                api("work-status", "POST", {"state": state, "task": "Smoke"})
            elif segments:
                api("work-status", "DELETE")
            frames = []
            deadline = time.monotonic() + 20 + target / 1000
            while time.monotonic() < deadline:
                line = stream.readline()
                if not line:
                    time.sleep(.02)
                    continue
                batch = json.loads(line)
                if not batch["sandboxed"]:
                    raise RuntimeError("Unsandboxed renderer")
                for f in batch["videos"]:
                    if f["file"] not in files or f["at"] < request:
                        previous = f
                        continue
                    if frames and (frames[-1]["slot"], frames[-1]["file"]) != (f["slot"], f["file"]):
                        previous = frames[-1]
                        frames = []
                    frames.append(f)
                if not frames or frames[-1]["at"] - frames[0]["at"] < 1200:
                    continue
                first = frames[0]
                stable = [f for f in frames if f["opacity"] == 1 and f["at"] >= first["at"] + 250]
                if len(stable) >= 2 and stable[-1]["at"] - stable[0]["at"] >= target:
                    break
            else:
                raise TimeoutError(f"Missing cadence interval: {state}")
            count = sources[first["file"]]["sourceFrames"]
            if abs(first["duration"] - count / FPS) > .001:
                raise ValueError(f"Unexpected playback duration: {first['file']}")
            row = dict(state=state, file=first["file"], durationSec=first["duration"], sourceFrames=count,
                       all=intervals(frames), stable=intervals(stable))
            if segments:
                opaque = next(f for f in frames if f["opacity"] == 1)
                row.update(visibleMs=round(first["at"] - request, 2),
                           opaqueMs=round(opaque["at"] - request, 2),
                           fromFile=previous["file"], handoffMs=round(first["at"] - previous["at"], 2))
            segments.append(row)
            previous = frames[-1]
    return {
        "method": "After smoke, no screenshots. Visible front rVFC expectedDisplayTime; nearest-rank p95. "
                  "Stable: opacity=1 from 250ms after first visible callback; >=2 cycles for working/waiting. "
                  "Quality counters: last minus first. "
                  "visibleMs/opaqueMs: POST or DELETE start to first opacity>0/=1 frame (epoch ms). "
                  "handoffMs: last visible outgoing to first visible incoming video frame, including holds.",
        "segments": segments,
    }


def exercise(home, pet, animations, measure=False):
    runtime = home / "dsh-pet/standalone-runtime.json"
    deadline = time.monotonic() + 10
    while not runtime.exists() and time.monotonic() < deadline:
        time.sleep(0.05)
    info = json.loads(runtime.read_text())
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def api(path, method="GET", data=None):
        req = urllib.request.Request(
            f"http://127.0.0.1:{info['port']}/dsh-pet-7340/{path}",
            method=method,
            data=json.dumps(data).encode() if data else None,
            headers={"X-DSH-Pet-Token": info["token"], "Content-Type": "application/json"},
        )
        with opener.open(req, timeout=3) as resp:
            return json.loads(resp.read() or b"{}")

    config = api("config")
    if not any(p["id"] == pet for p in config.get("daimao", {}).get("pets", [])):
        raise RuntimeError(f"Missing {pet}: {list(config)}")
    work = animations["events"]["workStatus"]
    names = dict(zip(("thinking", "working", "result", "waiting", "success", "error"), work))
    samples = []
    sources = {}
    with (home / "samples").open() as stream:
        for state in ["idle", "working", "waiting", "success", "idle", "error", "idle"]:
            start = time.monotonic()
            if state != "idle":
                api("work-status", "POST", {"state": state, "task": "Smoke"})
            elif samples:
                api("work-status", "DELETE")
            stream.seek(0, 2)
            expected = animations["idle"] if state == "idle" else names[state]
            if isinstance(expected, str):
                expected = [expected]
            last = []
            while time.monotonic() < start + 18:
                line = stream.readline()
                if not line:
                    time.sleep(0.05)
                    continue
                observation = json.loads(line)
                videos = observation["videos"]
                if videos:
                    last = videos
                for video in videos:
                    file = video["file"]
                    lo, hi = video["alpha"]
                    if (
                        file in [n + ".webm" for n in expected]
                        and lo < 10
                        and hi > 200
                        and video["frames"] > 1
                        and video["time"] > 0.25
                    ):
                        if not observation["sandboxed"]:
                            raise RuntimeError("Unsandboxed renderer")
                        elapsed = round(time.monotonic() - start, 3)
                        if file not in sources:
                            sources[file] = check_source(home, file)
                        samples.append(dict(state=state, elapsed=elapsed, **video, **sources[file]))
                        break
                else:
                    continue
                break
            else:
                raise TimeoutError(f"{state} expected {expected}, last video: {last}")
    report = {
        "host": "dsh-pet@0.4.14",
        "electron": observation["electron"],
        "sandboxed": observation.get("sandboxed"),
        "pet": pet,
        "samples": samples,
    }
    if measure:
        report["cadence"] = cadence(home, api, dict(names, idle=animations["idle"]), sources)
    return report


def run(home, pet, animations, measure=False):
    (home / "samples").touch()
    (home / "observe.cjs").write_text(OBSERVER)
    launch = home / "launch"
    launch.write_text(f"""#!/bin/sh
for arg do case "$arg" in *no-sandbox*|*disable*san*box*) exit 2;; esac; done
exec {shlex.quote(str(ROOT / "electron/electron"))} --enable-sandbox --disable-gpu --require "$HOME/observe.cjs" "$@"
""")
    launch.chmod(0o700)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    command = [
        "prlimit",
        "--core=0",
        "xvfb-run",
        "-a",
        "-s",
        "-screen 0 1280x1024x24 -nolisten tcp",
        shutil.which("node"),
        PACKAGE / "lib/standalone.js",
        "--port",
        str(port),
    ]
    with open(os.devnull, "w") as log:
        host = subprocess.Popen(
            command,
            cwd=home,
            env=environment(home),
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            return exercise(home, pet, animations, measure)
        finally:
            try:
                runtime = home / "dsh-pet/standalone-runtime.json"
                if runtime.exists():
                    pid = json.loads(runtime.read_text())["pid"]
                    if os.getpgid(pid) == host.pid:
                        os.kill(pid, signal.SIGTERM)
                else:
                    os.killpg(host.pid, signal.SIGTERM)
                host.wait(timeout=4)
            except (ProcessLookupError, subprocess.TimeoutExpired):
                pass
            try:
                os.killpg(host.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            host.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--cadence", action="store_true")
    args = parser.parse_args()
    meta = json.loads((PACKAGE / "package.json").read_text())
    if (meta["name"], meta["version"]) != ("dsh-pet", "0.4.14"):
        raise ValueError("Expected dsh-pet@0.4.14")
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        home = Path(tmp)
        pet, animations = stage(args.folder, home)
        print(json.dumps(run(home, pet, animations, args.cadence), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
