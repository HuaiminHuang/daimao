"""Build the offline review page beside the exported manifest."""

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

PAGE = r"""<!doctype html>
<html lang="zh-CN">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>呆猫 · 动作库 __VERSION__</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#f6f5f1;color:#27282c;font:14px/1.45 system-ui,"PingFang SC","Microsoft YaHei",sans-serif;
  --accent:#b5462e;--quiet:#696969;--line:#e5e3dd;--ink:#27282c}
header,main,footer{width:min(1220px,95%);margin:auto}
header,.row,.group,footer{display:flex;align-items:center;gap:8px}
header,.row{justify-content:space-between}
header{height:74px}
h1,h2{margin:0;font-size:20px;letter-spacing:.04em}
h2{font-size:17px}
small,footer,#detail{color:var(--quiet);font-size:12px}
.mark{width:30px;height:30px;border-radius:10px;background:#e07152;display:grid;place-items:center;color:white}
.mark:before{content:"";width:13px;height:10px;border:solid currentColor;border-width:0 3px;transform:skew(-16deg)}
main{display:grid;grid-template-columns:minmax(0,1fr) 364px;gap:16px}
section,nav{background:white;border:1px solid var(--line);border-radius:20px;padding:16px;min-width:0}
section{display:flex;flex-direction:column;gap:14px}
nav .row{padding:3px 4px 14px}
#list{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:5px}
#search{border:1px solid var(--line);color:var(--ink);background:white;
  border-radius:9px;padding:10px 12px;font:inherit;cursor:text;margin-bottom:12px}
#marks{display:flex;gap:6px;overflow-x:auto}
#marks:empty,#list button[hidden]{display:none}
#marks button{font-size:13px;background:#f8f8f6;border:1px solid var(--line)}
#marks button:hover{color:var(--accent);border-color:currentColor}
#marks small{padding-right:6px;font-variant-numeric:tabular-nums}
button{cursor:pointer;border:0;background:transparent;color:inherit;font:inherit;border-radius:9px;
  min-height:34px;padding:6px 11px;white-space:nowrap;touch-action:manipulation}
button:hover{background:#eeeae4}
button:focus-visible,input:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.switch{padding:3px;border-radius:12px;background:#f4f3ef;gap:2px}
.switch button{font-size:13px;min-height:30px}
.switch [aria-pressed=true]{background:white;box-shadow:0 1px 4px #26211f20;font-weight:600}
#list button{display:flex;flex-direction:column;align-items:flex-start;justify-content:center;gap:1px;
  height:clamp(40px,5.8vh,54px);padding:0 9px;background:#f8f8f6;font-size:13px}
#list small{font-size:11px;line-height:1.1}
#list button:hover{background:#efede8}
#list [aria-current=true],#list [aria-current=true]:hover,#repeat[aria-pressed=true]{
  color:var(--accent);background:#fcece5;box-shadow:inset 0 0 0 1px #edb6a7}
#list [aria-current=true] small{color:inherit}
#stage{background:#f1f0eb;position:relative;min-height:340px;flex:1;border-radius:13px;overflow:hidden}
#stage.dark{background:#242732}
#stage.large{min-height:min(768px,75vw,max(500px,70vh))}
video{position:absolute;inset:0;margin:auto;width:var(--size,768px);max-width:100%;max-height:100%;
  aspect-ratio:1;object-fit:contain;cursor:pointer}
#warning{position:absolute;inset:auto 10px 10px;margin:0;border-radius:8px;padding:10px;background:white;color:var(--accent)}
#detail,#counter{font-variant-numeric:tabular-nums}
#counter{font:13px ui-monospace,monospace;white-space:nowrap}
input{min-width:0;width:100%;margin:0;accent-color:var(--accent);cursor:pointer}
#play{background:var(--ink);color:white;min-width:68px}
#play:hover{background:#434448}
footer{justify-content:center;gap:18px;flex-wrap:wrap;padding:18px 0}
kbd{font:inherit;color:var(--ink);background:white;border:1px solid var(--line);padding:1px 6px;border-radius:5px}
@media(min-width:801px){
  /* Keep the viewport fixed at cuts and while filtering the catalog. */
  nav{display:flex;flex-direction:column;height:max(620px,calc(100vh - 94px))}
  #list{overflow-y:auto;overscroll-behavior:contain}
  #marks.reserved{display:flex;height:44px;align-items:flex-start;scrollbar-width:thin}
}
@media(max-width:980px){
  main{grid-template-columns:minmax(0,1fr) 320px;gap:10px}
  section,nav{padding:10px}
  button{padding:6px 8px}
  #list button{padding:0 5px}
  .row{flex-wrap:wrap}
}
@media(max-width:800px){
  main{grid-template-columns:1fr}
  header{height:58px}
  #stage{min-height:min(85vw,52vh)}
  #list{grid-template-columns:repeat(auto-fit,minmax(137px,1fr))}
  .group,footer{gap:4px}
  .switch button{padding:5px 7px}
  section{gap:10px}
  footer{gap:10px}
}
</style>
<header>
  <div class="group"><span class="mark"></span><h1>呆猫动作库</h1><small>__VERSION__</small></div>
  <small id="format"></small>
</header>
<main>
  <section aria-label="动作预览">
    <div class="row">
      <div class="group switch" id="mode">
        <button aria-pressed="true">单个动作</button><button aria-pressed="false" title="连续演示全部动作">整套串播</button>
      </div>
      <span id="position"></span>
    </div>
    <div class="row">
      <div class="group switch" id="background">
        <button aria-pressed="true">浅色</button><button aria-pressed="false">深色</button>
      </div>
      <div class="group switch" id="size" aria-label="预览尺寸">
        <button>180</button><button aria-pressed="true">320</button><button>大尺寸</button>
      </div>
    </div>
    <div id="stage" style="--size:320px">
      <video muted playsinline preload="auto" title="点击播放或暂停"></video>
      <p id="warning" role="alert" hidden></p>
    </div>
    <div class="row"><h2 id="title"></h2><span id="detail"></span></div>
    <div class="group">
      <input type="range" min="1" value="1" aria-label="当前帧">
      <output id="counter"></output>
    </div>
    <div class="row">
      <div class="group">
        <button id="back">上一帧</button><button id="play">播放</button><button id="forward">下一帧</button>
      </div>
      <div class="group switch" id="rate" aria-label="播放速度">
        <button>0.25×</button><button>0.5×</button><button aria-pressed="true">1×</button>
      </div>
      <button id="repeat" aria-pressed="true">循环</button>
    </div>
    <div id="marks" role="group" aria-label="动作分解"></div>
  </section>
  <nav aria-label="选择动作">
    <div class="row"><h2>动作目录</h2><small id="count" aria-live="polite"></small></div>
    <input type="search" id="search" placeholder="搜索动作或分解姿势" aria-label="搜索动作或分解姿势">
    <div id="list"></div>
  </nav>
</main>
<footer>
  <span><kbd>空格</kbd> 播放 / 暂停</span><span><kbd>←</kbd> <kbd>→</kbd> 逐帧</span>
  <span><kbd>↑</kbd> <kbd>↓</kbd> 切换动作</span><span><kbd>Home</kbd> <kbd>End</kbd> 首尾帧</span>
  <span><kbd>L</kbd> 循环</span>
</footer>
<script type="application/json" id="manifest">__DATA__</script>
<script>
'use strict';
const $ = id => document.getElementById(id);
const {fps,clips,sequence} = JSON.parse($('manifest').textContent);
const breakdowns = __MARKS__;
const names = {
  ...__SHOWS__,
  Idle:'待机', SleepIn:'入睡', Sleep:'熟睡', SleepOut:'醒来',
  Working:'工作', Done:'完成', Error:'出错', Groove:'加速踏步', WorkLand:'半步收势',
  ThinkingIn:'开始思考', Thinking:'思考', ThinkingOut:'结束思考',
  WaitingIn:'开始等待', Waiting:'等待', WaitingOut:'结束等待',
  DragIn:'提起', Drag:'拖动', DragOut:'放下',
  WorkIn:'起拍',WorkOut:'收拍',SideIn:'转身',SideRun:'侧身小跑',SideLook:'回头偷看',SideOut:'跳回正面'
};
const kinds = {loop:'循环',once:'单次',enter:'进入',hold:'保持',exit:'退出'};
const video = document.querySelector('video'), bar = document.querySelector('input[type=range]');
const order = sequence.map(name => clips.findIndex(c => c.name === name));
const track = '__TRACK__';
if (!track) {
  const button = $('mode').lastElementChild;
  button.disabled = true;
  button.title = '请备齐 WebM 文件并重新生成评审页';
}
let total = 0;
const starts = order.map(i => {
  const start = total;
  total += clips[i].frames;
  return start;
});
let index = 0, position = 0, series = false, repeat = true;
$('format').textContent = `768 × 768 · ${fps} fps`;
$('count').textContent = `${clips.length} 个动作`;
const tiles = clips.map(({name},i) => {
  const button = document.createElement('button');
  button.textContent = names[name] || name;
  const code = document.createElement('small');
  code.textContent = name;
  button.append(code);
  button.onclick = () => {
    openClip(i);
    if ($('stage').getBoundingClientRect().top < 0)
      document.querySelector('section').scrollIntoView();
  };
  $('list').append(button);
  return button;
});
const cues = clips.map(({name,frames}) => (breakdowns[name] || []).filter(([f]) => f < frames));
$('marks').classList.toggle('reserved',cues.some(row => row.length));
function revealCurrent() {
  const list = $('list'), tile = tiles[index];
  if (tile.hidden || list.scrollHeight <= list.clientHeight) return;
  const top = tile.getBoundingClientRect().top - list.getBoundingClientRect().top;
  if (top < 0 || top + tile.offsetHeight > list.clientHeight) list.scrollTop += top;
}
$('search').oninput = e => {
  const query = e.target.value.toLowerCase().trim();
  let count = 0;
  tiles.forEach((button,i) => {
    const text = [button.textContent,...cues[i].map(([,label]) => label)].join(' ');
    button.hidden = !text.toLowerCase().includes(query);
    if (!button.hidden) count++;
  });
  $('count').textContent = count ? `${count} 个动作` : '没有匹配的动作';
  revealCurrent();
};
function select(id, i) {
  Array.from($(id).children).forEach((b,j) => b.setAttribute('aria-pressed',j === i));
}
function options(id, change) {
  Array.from($(id).children).forEach((b,i) => b.onclick = () => {
    select(id,i);
    change(i);
  });
}
options('size',i => {
  $('stage').style.setProperty('--size',['180px','320px','768px'][i]);
  $('stage').classList.toggle('large',i === 2);
});
options('background',i => $('stage').classList.toggle('dark',i === 1));
options('rate',i => { video.defaultPlaybackRate = video.playbackRate = [.25,.5,1][i]; });
options('mode',i => i ? openClip(order[0],true) : openClip(index));
function loop() {
  video.loop = repeat;
  $('repeat').setAttribute('aria-pressed',repeat);
  $('repeat').title = series ? '循环整套动作' : '循环当前动作';
}
$('repeat').onclick = () => { repeat = !repeat; loop(); };
function play() {
  video.play().catch(error => {
    if (error.name === 'NotAllowedError') $('play').textContent = '播放';
  });
}
function describe(i, step) {
  index = i;
  position = step;
  const {name,kind,frames} = clips[i];
  $('position').textContent = series ? `第 ${step+1} / ${order.length} 段` : '';
  tiles.forEach((b,j) => b.setAttribute('aria-current',i === j));
  revealCurrent();
  $('title').textContent = `${names[name] || ''}  ${name}`;
  $('detail').textContent = `${kinds[kind] || kind} · ${(frames/fps).toFixed(2)} 秒`;
  bar.max = frames;
  $('marks').replaceChildren(...cues[i].map(([frame,label]) => {
    const button = document.createElement('button');
    const n = document.createElement('small');
    n.textContent = `${frame+1}`;
    button.append(n,label);
    button.onclick = () => seek(frame+1);
    return button;
  }));
  $('marks').scrollLeft = 0;
}
function openClip(i, all = false) {
  pendingFrame = null;
  series = all;
  select('mode',Number(series));
  describe(i,0);
  $('warning').hidden = true;
  repeat = series || ['loop','hold'].includes(clips[i].kind);
  loop();
  video.src = series ? track : clips[i].file;
  display(1);
  play();
}
video.onerror = () => {
  $('warning').textContent = `无法播放 ${video.getAttribute('src')}，请检查文件路径或使用支持透明 WebM 的 Chrome / Edge。`;
  $('warning').hidden = false;
  $('play').textContent = '重试';
};
video.onplay = () => $('play').textContent = '暂停';
video.onended = () => update();
function toggle() {
  if (video.error) openClip(series ? order[0] : index,series);
  else if (!video.paused) video.pause();
  else play();
}
$('play').onclick = video.onclick = toggle;
function display(frame) {
  bar.value = frame;
  $('counter').textContent = `${frame} / ${bar.max} 帧`;
}
function locate(n) {
  if (series) {
    const step = starts.findLastIndex(start => start <= n);
    if (step !== position) describe(order[step],step);
    n -= starts[step];
  }
  display(n+1);
}
function update() {
  const n = Math.min((series ? total : +bar.max)-1,Math.floor(video.currentTime*fps));
  if (n !== (series ? starts[position] : 0) + Number(bar.value)-1) locate(n);
}
let animation;
function tick() {
  cancelAnimationFrame(animation);
  if (!video.paused) {
    update();
    animation = requestAnimationFrame(tick);
  }
}
video.onplaying = tick;
let pendingFrame = null;
video.onpause = () => {
  $('play').textContent = '播放';
  if (pendingFrame === null) update();
};
// Coalesce rapid scrubbing. Overlapping seeks across VP9 keyframes can stall Chromium.
function flushSeek() {
  if (video.seeking || pendingFrame === null) return;
  // Seek inside the frame to avoid rounded WebM timestamps at frame boundaries.
  video.currentTime = (pendingFrame+.5)/fps;
  pendingFrame = null;
}
video.onseeked = flushSeek;
function seek(frame) {
  video.pause();
  const n = Math.max(0,Math.min((series ? total : +bar.max)-1,
    (series ? starts[position] : 0)+frame-1));
  pendingFrame = n;
  locate(n);
  flushSeek();
}
bar.oninput = () => seek(+bar.value);
$('back').onclick = () => seek(+bar.value-1);
$('forward').onclick = () => seek(+bar.value+1);
document.addEventListener('keydown',e => {
  if (e.ctrlKey || e.metaKey || e.altKey || e.target === $('search')) return;
  const actions = {
    ' ':toggle, ArrowLeft:$('back').onclick, ArrowRight:$('forward').onclick,
    Home:() => seek(1), End:() => seek(+bar.max), l:$('repeat').onclick,
    ArrowUp:() => openClip((index+clips.length-1)%clips.length),
    ArrowDown:() => openClip((index+1)%clips.length)
  };
  const action = actions[e.key === 'L' ? 'l' : e.key];
  if (action) {
    e.preventDefault();
    if (!e.repeat || e.key.startsWith('Arrow')) action();
  }
});
openClip(0);
</script>
</html>
"""


def check_track(track, sequence, fps):
    probe = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-of", "json", "-show_entries",
        "stream=codec_name,width,height,time_base,r_frame_rate:stream_tags=alpha_mode:"
        "packet=pts,flags:packet_side_data=side_data_type:format=duration", track,
    ]))
    (stream,) = probe["streams"]
    packets = probe["packets"]
    count = sum(c["frames"] for c in sequence)
    if (
        stream["codec_name"] != "vp9"
        or stream["time_base"] != "1/1000"
        or stream["r_frame_rate"] != f"{fps}/1"
        or (stream["width"], stream["height"]) != (768, 768)
        or not any(k.lower() == "alpha_mode" and v == "1" for k, v in stream.get("tags", {}).items())
        or len(packets) != count
        or abs(float(probe["format"]["duration"]) - count / fps) > .001
    ):
        raise ValueError(f"Unexpected format, frame count or duration: {track}")
    for i, packet in enumerate(packets):
        if abs(packet["pts"] - i * 1000 / fps) > .5 or not any(
            d["side_data_type"] == "Matroska BlockAdditional" for d in packet.get("side_data_list", [])
        ):
            raise ValueError(f"Bad timestamp or missing alpha at frame {i+1}: {track}")
    offset = 0
    for clip in sequence:
        if "K" not in packets[offset]["flags"]:
            raise ValueError(f"Missing keyframe at {clip['name']}")
        offset += clip["frames"]


def build_track(root, data):
    clips = {c["name"]: c for c in data["clips"]}
    fps = data["fps"]
    if fps != 30 or not clips or len(clips) != len(data["clips"]):
        raise ValueError("Expected unique clips at 30 fps")
    if not isinstance(data["sequence"], list) or not data["sequence"] or set(data["sequence"]) - clips.keys():
        raise ValueError("Invalid sequence")
    for name, clip in clips.items():
        if (not re.fullmatch(r"[\w-]+", name, re.ASCII) or clip["file"] != f"webm/{name}.webm"
                or type(clip["frames"]) is not int or clip["frames"] < 1):
            raise ValueError(f"Invalid clip: {name}")
    sequence = [clips[name] for name in data["sequence"]]
    for clip in clips.values():
        path = root / clip["file"]
        if path.is_symlink() or path.parent.is_symlink():
            raise ValueError(f"Invalid media path: {path}")
        if path.is_file():
            check_track(path, [clip], fps)
    if not all((root / c["file"]).is_file() for c in sequence):
        return ""
    with tempfile.TemporaryDirectory(dir=root) as scratch:
        track = Path(scratch) / "review.webm"
        with tempfile.NamedTemporaryFile("w", dir=root, encoding="utf8") as playlist:
            for clip in sequence:
                playlist.write(f"file {clip['file']}\n")
            playlist.flush()
            # WebM uses millisecond ticks. Round on the global frame grid, never per clip.
            subprocess.run([
                "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-f", "concat",
                "-i", playlist.name, "-map", "0:v:0", "-c", "copy", "-fflags", "+bitexact",
                "-bsf:v", f"setts=ts=round(N*1000/{fps}):duration=round((N+1)*1000/{fps})-round(N*1000/{fps})",
                track,
            ], check=True)
        check_track(track, sequence, fps)
        digest = hashlib.sha256(track.read_bytes()).hexdigest()
        output = root / f"review-{digest[:16]}.webm"
        # Publish only a complete track. Never replace a pre-existing file.
        if output.exists() and hashlib.sha256(output.read_bytes()).hexdigest() != digest:
            output = root / f"review-{digest}.webm"
        if not output.exists():
            os.link(track, output)
        elif hashlib.sha256(output.read_bytes()).hexdigest() != digest:
            raise FileExistsError(output)
        return output.name


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from score import MARKS

    from daimao.contracts.animation import SHOWS
    from daimao.release import LOCAL_ROOT, VERSION

    root = Path(os.getenv("DAIMAO_ASSETS") or LOCAL_ROOT)
    data = json.loads((root / "manifest.json").read_text(encoding="utf8"))
    version = data.get("version", "0.4")
    if version not in ("0.4", VERSION):
        raise ValueError("Unknown review album")

    def payload(value):
        return json.dumps(value, ensure_ascii=False).replace("<", r"\u003c")

    page = (PAGE.replace("__TRACK__", build_track(root, data)).replace("__VERSION__", f"V{version}")
            .replace("__MARKS__", payload(MARKS if version == VERSION else {}))
            .replace("__SHOWS__", payload(SHOWS)).replace("__DATA__", payload(data)))
    with tempfile.TemporaryDirectory(dir=root) as scratch:
        temp = Path(scratch) / "index.html"
        temp.write_text(page, encoding="utf8")
        temp.replace(root / temp.name)


if __name__ == "__main__":
    main()
