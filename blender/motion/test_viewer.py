"""Run directly. Set VIEWER_BROWSER to a headless shell with Playwright on NODE_PATH for media tests."""

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class ViewerTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name) / "动作 审阅"
        self.root.mkdir()
        self.script = Path(__file__).with_name("viewer.py").resolve()
        self.data = dict(
            fps=30,
            clips=[
                dict(name="Idle", frames=29, kind="loop", file="webm/Idle.webm"),
                dict(name="Wave", frames=29, kind="once", file="webm/Wave.webm"),
            ],
            sequence=["Wave", "Idle", "Wave"],
        )

    def test_character_name(self):
        self.build()
        page = (self.root / "index.html").read_text()
        self.assertIn("呆猫", page)
        self.assertNotIn("呆毛", page)

    def build(self, ok=True):
        (self.root / "manifest.json").write_text(json.dumps(self.data), encoding="utf8")
        result = subprocess.run(
            [sys.executable, self.script],
            cwd=self.root.parent,
            env=dict(os.environ, DAIMAO_ASSETS=str(self.root)),
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        return self.root / "index.html"

    def test_offline_manifest_round_trip(self):
        self.data["note"] = "</script>测试"
        html = self.build().read_text(encoding="utf8")
        embedded = re.search(r'<script[^>]*type="application/json"[^>]*>(.*?)</script>', html, re.S)
        self.assertIsNotNone(embedded)
        self.assertEqual(json.loads(embedded[1]), self.data)
        self.assertNotRegex(html, r"https?://|fetch\(|<script[^>]+src=")

    def test_new_album_has_chinese_names_and_seekable_breakdowns(self):
        album = self.script.resolve().parents[2] / "daimao/albums/v0.5.json"
        self.data = json.loads(album.read_bytes())
        html = self.build().read_text()
        self.assertIn("V0.5", html)
        for label in ("咬狗尾巴草", "荷叶舟划水", "旋伞格挡", "闭眼拉住", "喷嚏", "屈身卸力"):
            self.assertIn(label, html)

    def make_media(self, source="testsrc2"):
        media = self.root / "webm"
        media.mkdir()
        subprocess.run(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                f"{source}=size=768x768:rate=30:duration=1,format=yuva420p,"
                "pad=iw+100:ih+100:50:50:color=black@0,crop=768:768:0:0",
                "-frames:v", "29", "-c:v",
                "libvpx-vp9",
                "-deadline",
                "realtime",
                media / "Idle.webm",
            ],
            check=True,
        )
        for clip in self.data["clips"][1:]:
            os.link(media / "Idle.webm", self.root / clip["file"])

    def test_track_preserves_vp9_alpha_and_timing(self):
        self.make_media()
        html = self.build().read_text()
        tracks = list(self.root.glob("review-*.webm"))
        self.assertEqual(len(tracks), 1)
        track = tracks[0]
        self.assertIn(track.name, html)
        probe = json.loads(subprocess.check_output([
            "ffprobe", "-v", "error", "-of", "json", "-show_packets", "-show_streams",
            "-show_format", track,
        ]))
        self.assertEqual(float(probe["format"]["duration"]), 2.9)
        self.assertEqual(probe["streams"][0]["codec_name"], "vp9")
        self.assertEqual([p["pts"] for p in probe["packets"]], [round(i*1000/30) for i in range(87)])

        def hashes(path):
            return [line.split()[-1] for line in subprocess.check_output([
                "ffmpeg", "-v", "error", "-c:v", "libvpx-vp9", "-i", path,
                "-vf", "format=yuva420p", "-f", "framemd5", "-"
            ], text=True).splitlines() if not line.startswith("#")]

        self.assertEqual(hashes(track), hashes(self.root / "webm/Idle.webm") * 3)
        track.write_bytes(b"existing file")
        self.build()
        self.assertEqual(track.read_bytes(), b"existing file")
        self.assertNotIn(track.name, (self.root / "index.html").read_text())

    def test_reject_invalid_manifest_before_publishing_even_if_missing_media(self):
        self.data["fps"] = 24
        self.assertFalse(self.build(False).exists())
        self.data["fps"] = 30
        self.data["clips"].append(dict(name="WorkLand", kind="once", frames=8, file="../escape.webm"))
        self.assertFalse(self.build(False).exists())

    def test_reject_wrong_source_frame_count_outside_sequence(self):
        self.make_media()
        self.data["sequence"] = ["Idle"]
        self.data["clips"][1]["frames"] = 30
        self.assertFalse(self.build(False).exists())

    def test_publish_does_not_follow_existing_index_link(self):
        old = self.root / "previous.html"
        old.write_text("previous version")
        (self.root / "index.html").symlink_to(old)
        self.build()
        self.assertEqual(old.read_text(), "previous version")

    @unittest.skipUnless(os.getenv("VIEWER_BROWSER"), "optional isolated headless playback")
    def test_check_short_repeated_sequence(self):
        self.make_media("color")
        self.build()
        subprocess.run(["node", self.script.with_name("check_viewer.cjs"), "--from-first-frame"],
                       env=dict(os.environ, DAIMAO_ASSETS=str(self.root)), check=True, timeout=30)

    @unittest.skipUnless(os.getenv("VIEWER_BROWSER"), "optional isolated headless playback")
    def test_local_playback(self):
        for name in (
            "Look SleepIn Sleep SleepOut Working Walk Bow Done Error ThinkingIn Thinking "
            "ThinkingOut WaitingIn Waiting WaitingOut Pet Caught DragIn Drag DragOut "
            "Groove Listen Rub Peekaboo Dance FoxtailIdle Foxtail Flutter WorkLand Nibble"
        ).split():
            kind = "enter" if name.endswith("In") else "exit" if name.endswith("Out") else "loop"
            if name in ("WorkLand", "FoxtailIdle", "Foxtail", "Nibble"):
                kind = "once"
            self.data["clips"].append(dict(name=name, frames=29, kind=kind, file=f"webm/{name}.webm"))
        self.data["version"] = "0.5"
        for i in range(14):
            self.data["clips"].append(dict(name=f"Extra{i}", frames=29, kind="loop", file=f"webm/Extra{i}.webm"))
        self.make_media()
        page = self.build()
        subprocess.run(
            [
                "node",
                "-e",
                r"""
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
(async () => {
  const browser = await chromium.launch({executablePath:process.env.VIEWER_BROWSER,chromiumSandbox:true});
  try {
    const p = await browser.newPage({offline:true});
    p.setDefaultTimeout(5000);
    const errors = [];
    p.on('pageerror', e => errors.push(e.message));
    await p.goto(process.argv[1]);
    const v = p.locator('video:visible');
    const click = name => p.getByRole('button',{name,exact:true}).click();
    await p.waitForFunction(() => document.querySelector('video').currentTime > 0);
    await p.keyboard.press('Space');
    assert(await v.evaluate(e => e.paused));
    assert(await p.locator('#play').evaluate(e => e.getBoundingClientRect().bottom <= innerHeight));
    await p.keyboard.press('Home');
    await p.keyboard.press('ArrowRight');
    await p.keyboard.press('ArrowRight');
    await p.keyboard.press('ArrowLeft');
    await p.waitForFunction(() => !document.querySelector('video').seeking);
    assert.equal(await v.evaluate(e => Math.floor(e.currentTime*30)), 1);
    await click('0.5×');
    assert.equal(await v.evaluate(e => e.playbackRate), .5);
    for (const n of [180,320]) {
      await click(String(n));
      assert.equal((await v.boundingBox()).width,n);
    }
    await click('大尺寸');
    assert((await v.boundingBox()).height > 480);
    await click('深色');
    const corner = () => v.screenshot({clip:undefined}).then(buf =>
      require('node:child_process').execFileSync('ffmpeg',['-loglevel','error','-i','pipe:0',
      '-vf','crop=2:2:12:12','-pix_fmt','rgb24','-f','rawvideo','pipe:1'],{input:buf})[0]);
    assert(await corner() < 70);
    await click('浅色');
    assert(await corner() > 215);
    await click('320');
    await click('整套串播');
    const step = n => p.waitForFunction(n => document.querySelector('#position').textContent.includes(`第 ${n} / 3`),n);
    await step(1);
    await step(2);
    assert.equal(await v.evaluate(e => e.duration),2.9);
    assert.equal(await v.evaluate(e => e.playbackRate),.5);
    await click('1×');
    assert.equal(await p.locator('[aria-current=true] small').innerText(),'Idle');
    await step(3);
    await p.keyboard.press('Home');
    await p.keyboard.press('ArrowLeft');
    await step(2);
    assert.equal(await p.getByRole('slider').inputValue(),'29');
    await p.keyboard.press('ArrowRight');
    await step(3);
    assert.equal(await p.getByRole('slider').inputValue(),'1');
    await p.waitForFunction(() => !document.querySelector('video').seeking);
    assert.equal(await v.evaluate(e => Math.floor(e.currentTime*30)),58);
    await p.getByRole('slider').evaluate(e => {
      e.value = '12';
      e.dispatchEvent(new Event('input'));
    });
    await p.waitForFunction(() => !document.querySelector('video').seeking);
    assert.equal(await v.evaluate(e => Math.floor(e.currentTime*30)),69);
    await p.evaluate(() => {
      const bar = document.querySelector('input[type=range]');
      for (const frame of [29,1,28,1,29,2,29,1,17]) {
        bar.value = frame;
        bar.dispatchEvent(new Event('input'));
      }
    });
    await p.waitForFunction(() => !document.querySelector('video').seeking);
    assert.equal(await v.evaluate(e => Math.floor(e.currentTime*30)),74);
    assert.equal(await p.getByRole('slider').inputValue(),'17');
    await click('深色');
    assert(await corner() < 70);
    await click('浅色');
    assert(await corner() > 215);
    await p.keyboard.press('End');
    await p.keyboard.press('Space');
    await step(1);
    assert(await v.evaluate(e => e.loop && e.currentTime < 1));
    const active = name => p.waitForFunction(n => document.querySelector('video').src.endsWith(n+'.webm'),name);
    await p.getByRole('button',{name:/Wave/}).click();
    await active('Wave');
    assert(!await v.evaluate(e => e.loop));
    await p.waitForFunction(() => document.querySelector('video').ended);
    await p.keyboard.press('l');
    assert(await v.evaluate(e => e.loop));
    for (const [label, name] of [['举起狗尾巴草','FoxtailIdle'], ['摇狗尾巴草','Foxtail']]) {
      await p.getByRole('button',{name:new RegExp(label)}).click();
      await active(name);
      assert(!await v.evaluate(e => e.loop));
    }
    await p.getByRole('button',{name:/待机/}).click();
    await active('Idle');
    assert(await v.evaluate(e => e.loop));
    await click('循环');
    await p.waitForFunction(() => document.querySelector('video').ended);
    await p.setViewportSize({width:375,height:780});
    assert(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await p.getByRole('button',{name:/DragOut/}).click();
    await active('DragOut');
    assert(!await v.evaluate(e => e.loop));
    assert(await v.evaluate(e => e.getBoundingClientRect().top >= 0));
    await p.keyboard.press('ArrowUp');
    await active('Drag');
    await p.getByRole('button',{name:/半步收势/}).click();
    await active('WorkLand');
    assert(!await v.evaluate(e => e.loop));
    await p.getByRole('button',{name:/加速踏步/}).click();
    await active('Groove');
    assert(await v.evaluate(e => e.loop));
    await p.getByRole('button',{name:/Drag$/,exact:false}).click();
    await p.keyboard.press('ArrowUp');
    await active('DragIn');
    assert(!await v.evaluate(e => e.loop));
    await p.keyboard.press('ArrowDown');
    await active('Drag');
    const search = p.getByRole('searchbox');
    await search.fill('咬狗尾巴');
    assert.equal(await p.locator('#list button:visible').count(),1);
    await p.getByRole('button',{name:/咬狗尾巴草/}).click();
    await active('Nibble');
    await p.getByRole('button',{name:/发现绒穗/}).click();
    await p.waitForFunction(() => !document.querySelector('video').seeking);
    assert.equal(await v.evaluate(e => Math.floor(e.currentTime*30)),24);
    // A cue row appearing at a cut must not move the character's feet.
    await p.setViewportSize({width:1280,height:840});
    const marked = await v.boundingBox();
    await search.fill('');
    const visibleCurrent = () => p.locator('#list').evaluate(list => {
      const clip = list.querySelector('[aria-current=true]').getBoundingClientRect();
      const bounds = list.getBoundingClientRect();
      return clip.top >= bounds.top-1 && clip.bottom <= bounds.bottom+1;
    });
    assert(await visibleCurrent(), 'clearing the filter lost the current take');
    const cleared = await v.boundingBox();
    assert(Math.abs(marked.y-cleared.y) < 1, `filter moved video from ${marked.y} to ${cleared.y}`);
    await p.getByRole('button',{name:/待机/}).click();
    await active('Idle');
    const unmarked = await v.boundingBox();
    assert(Math.abs(marked.y-unmarked.y) < 1, `video jumped from ${marked.y} to ${unmarked.y}`);
    await p.getByRole('button',{name:/咬狗尾巴草/}).click();
    await active('Nibble');
    await p.getByRole('button',{name:/发现绒穗/}).click();
    await p.waitForFunction(() => !document.querySelector('video').seeking);
    await search.fill('Duckling');
    await p.keyboard.press('Home');
    assert.equal(await p.locator('input[type=range]').inputValue(),'25');
    await search.fill('');
    assert.deepEqual(errors,[]);
  } finally { await browser.close(); }
})().catch(e => {console.error(e);process.exitCode=1});
""",
                page.as_uri(),
            ],
            env=dict(os.environ, HOME=str(self.root.parent)),
            check=True,
        )


if __name__ == "__main__":
    unittest.main()
