// Run against the complete offline review page, at normal playback speed.
// --from-first-frame measures playback after preloading; the default checks immediate autoplay.
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const {pathToFileURL} = require('node:url');
const {parseArgs} = require('node:util');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const {values} = parseArgs({options:{'from-first-frame':{type:'boolean',default:false}}});

async function check(browser) {
  const page = await browser.newPage({offline:true});
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  const root = process.env.DAIMAO_ASSETS || path.join(__dirname,'../local/v0.6');
  await page.goto(pathToFileURL(path.join(root,'index.html')).href);
  const manifest = JSON.parse(await page.locator('#manifest').textContent());
  assert.equal(manifest.fps,30);
  const source = path.join(root,'manifest.json');
  if (fs.existsSync(source)) assert.deepEqual(manifest,JSON.parse(fs.readFileSync(source,'utf8')));
  assert(await page.locator('#mode button:last-child').isEnabled(),'Missing continuous track');
  await page.waitForFunction(() => document.querySelector('video').readyState >= 2);
  const result = await page.evaluate(async fromFirstFrame => {
    const {fps,clips,sequence} = JSON.parse(document.querySelector('#manifest').textContent);
    let total = 0;
    const starts = sequence.map(name => {
      const start = total;
      total += clips.find(c => c.name === name).frames;
      return start;
    });
    const video = document.querySelector('video');
    const frames = [], gaps = [], cuts = [], events = [];
    let id, last, firstPaused, loads = 0;
    function frame(now, {mediaTime,expectedDisplayTime}) {
      const n = Math.round(mediaTime*fps);
      if (last !== undefined) {
        const gap = expectedDisplayTime-last;
        gaps.push(gap);
        if (starts.includes(n)) cuts.push(gap);
      }
      frames.push(n);
      last = expectedDisplayTime;
      id = video.requestVideoFrameCallback(frame);
      if (frames.length === 1) firstPaused = video.paused && video.currentTime === 0;
      if (fromFirstFrame && frames.length === 1) {
        // The compositor may present frame zero before the next frame is ready.
        const resume = () => document.querySelector('#play').click();
        if (video.readyState >= video.HAVE_FUTURE_DATA) resume();
        else video.addEventListener('canplay',resume,{once:true});
      }
    }
    video.addEventListener('loadstart', () => {
      loads++;
      if (id) video.cancelVideoFrameCallback(id);
      id = video.requestVideoFrameCallback(frame);
    });
    for (const type of ['waiting','stalled','emptied','seeking'])
      video.addEventListener(type, () => { if (frames.length) events.push(type); });
    await new Promise((resolve,reject) => {
      const timeout = setTimeout(() => reject(Error('playback timeout')),total*1000/fps+20000);
      video.addEventListener('ended', () => {
        if (!video.ended) return;
        clearTimeout(timeout);
        resolve();
      });
      document.querySelector('#mode button:last-child').click();
      if (video.paused || video.playbackRate !== 1) throw Error('Expected normal-speed autoplay');
      // Hold the new source at zero until its first actual frame callback.
      if (fromFirstFrame) video.pause();
      if (document.querySelector('#repeat').getAttribute('aria-pressed') === 'true')
        document.querySelector('#repeat').click();
    });
    const quality = video.getVideoPlaybackQuality();
    return {total,loads,events,firstPaused,callbacks:frames.length, duration:video.duration,
      first:frames[0],last:frames.at(-1),cuts:cuts.length,
      discontinuities:frames.filter((n,i) => i && n !== frames[i-1]+1).length,
      dropped:quality.droppedVideoFrames,decoded:quality.totalVideoFrames,
      maxGapMs:Math.max(...gaps),maxCutMs:Math.max(...cuts),
      p95Ms:gaps.sort((a,b) => a-b)[Math.floor(gaps.length*.95)]};
  },values['from-first-frame']);
  console.log(browser.version(),result);
  assert.deepEqual(errors,[]);
  assert.equal(result.loads,1);
  assert.deepEqual(result.events,[]);
  assert.equal(result.firstPaused,values['from-first-frame']);
  assert(Math.abs(result.duration-result.total/manifest.fps) <= .001);
  assert.equal(result.decoded,result.total);
  assert.equal(result.callbacks,result.total);
  assert.equal(result.first,0);
  assert.equal(result.last,result.total-1);
  assert.equal(result.cuts,manifest.sequence.length-1);
  assert.equal(result.discontinuities,0);
  assert.equal(result.dropped,0);
  assert(result.maxGapMs < Math.ceil(2000/manifest.fps));
}

(async () => {
  const HOME = fs.mkdtempSync(path.join(os.tmpdir(),'viewer-'));
  try {
    const browser = await chromium.launch({executablePath:process.env.VIEWER_BROWSER,
      chromiumSandbox:true,env:{...process.env,HOME}});
    try { await check(browser); } finally { await browser.close(); }
  } finally { fs.rmSync(HOME,{recursive:true,force:true}); }
})().catch(e => {console.error(e);process.exitCode=1});
