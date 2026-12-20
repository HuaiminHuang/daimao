import assert from 'node:assert/strict'
import { execFile } from 'node:child_process'
import { mkdir, mkdtemp, readFile, rm } from 'node:fs/promises'
import { createRequire } from 'node:module'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import test from 'node:test'
import { fileURLToPath } from 'node:url'
import { promisify } from 'node:util'
import vm from 'node:vm'

const base = new URL('../../adapters/dsh-ui/', import.meta.url)
const entry = new URL('client.js', base)
const modules = process.env.DAIMAO_UI_MODULES

test('Cordis registers the persistent shell overlay and the session observer independently', async () => {
  const pkg = JSON.parse(await readFile(new URL('package.json', base)))
  assert.equal(pkg.name, 'dsh-plugin-daimao-ui')
  assert.equal(pkg.exports['./client'], './client.js')
  assert.equal(pkg.dsh.client.platform, 'web')
  assert.ok(pkg.dsh.client.inject.includes('@deepseek-ai/dsh-client-ui-conversation'))
  const server = await import(new URL(pkg.exports['.'], base))
  assert.equal(server.apply(), undefined)
  let bundle
  vm.runInNewContext(await readFile(entry, 'utf8'), {
    window: { __ModuleLoader__: { load(value) { bundle = value } } },
  })
  assert.equal(bundle.id, pkg.name)
  const plugin = bundle.factory(id => { assert.equal(id, 'react'); return {} })
  const entries = new Map()
  plugin.apply({ slots: {
    inject(_, mount) { mount() },
    register(options, component) { entries.set(options.name, { ...options, component }) },
  } })
  assert.equal(typeof entries.get('shell.overlay')?.component, 'function')
  const dock = entries.get('conversation.composer.dock')
  assert.equal(typeof dock.component, 'function')
  assert.ok(!['usage', 'activity'].includes(dock.id))
})

test('offline Chromium plays 30 fps, passes through complete bridges and releases the atlas', {
  skip: !modules && 'set DAIMAO_UI_MODULES to an offline React 18 + Playwright node_modules',
  timeout: 50000,
}, async t => {
  const require = createRequire(`${modules}/../package.json`)
  const { chromium } = require('playwright')
  const assets = process.env.DAIMAO_ASSETS || fileURLToPath(new URL('../../blender/local/v0.6/', import.meta.url))
  const sheet = await readFile(join(assets, 'dsh-ui/animation.webp'))
  const home = await mkdtemp(join(tmpdir(), 'daimao-ui-'))
  t.after(() => rm(home, { recursive: true, force: true }))
  const profile = join(home, 'profiles/web')
  await mkdir(profile, { recursive: true })
  await promisify(execFile)(fileURLToPath(new URL('../../bin/daimao', import.meta.url)),
    ['install', 'dsh-ui', '--dsh-home', home], { env: { ...process.env, DAIMAO_ASSETS: assets } })
  const source = await readFile(join(profile, 'dsh-plugin-daimao-ui/client.js'), 'utf8')
  const browser = await chromium.launch({
    headless: false, chromiumSandbox: true, executablePath: process.env.DAIMAO_UI_CHROMIUM,
  })
  t.after(() => browser.close())
  const page = await browser.newPage({ offline: true })
  const errors = []
  page.on('pageerror', e => errors.push(e.message))
  page.on('request', r => errors.push(r.url()))
  page.setDefaultTimeout(5000)
  await page.setContent(`<meta http-equiv="Content-Security-Policy"
    content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
    <div id="root"></div><input><button>send</button>`)
  for (const lib of ['react', 'react-dom']) {
    await page.addScriptTag({ path: `${modules}/${lib}/umd/${lib}.production.min.js` })
  }
  await page.evaluate(async encoded => {
    const reference = await createImageBitmap(new Blob([Uint8Array.fromBase64(encoded)]))
    const original = window.createImageBitmap
    window.bitmaps = []
    window.createImageBitmap = async (...args) => {
      const bitmap = await original(...args)
      bitmaps.push(bitmap)
      if (window.holdDecode) await new Promise(resolve => { window.releaseDecode = resolve })
      return bitmap
    }
    const schedule = window.setTimeout
    const cancel = window.clearTimeout
    window.timers = new Set()
    window.setTimeout = (fn, delay, ...args) => {
      const id = schedule(() => { timers.delete(id); fn(...args) }, delay)
      timers.add(id)
      return id
    }
    window.clearTimeout = id => { timers.delete(id); cancel(id) }
    const entries = {}
    window.__ModuleLoader__ = { load({ factory }) {
      factory(() => React).apply({ slots: {
        inject: (_, mount) => mount(),
        register: ({name}, component) => { entries[name] = component },
      } })
    } }
    const root = ReactDOM.createRoot(document.querySelector('#root'))
    window.dispose = () => root.unmount()
    window.show = ({ sessionId = 'a', running = false, tool = false, waiting = false, turn = 1, reason,
      bare, selected = sessionId, remount = 0 }) => {
      const location = reason ? { status: 'closed', end: { data: { reason: { kind: reason } } } } : { status: 'open' }
      const props = bare ? {} : {
        sessionId,
        useSession: select => select({ sessionId, running }),
        useSessionStatus: select => select(new Map([
          ['other', { pendingInteraction: {} }], [sessionId, { running, pendingInteraction: waiting ? {} : undefined }],
        ])),
        useChat: select => select({
          timeline: { turnOrder: [turn], turns: new Map([[turn, location]]) },
          legacy: { runningCalls: tool ? [{}] : [], get partial() { throw Error('content read') } },
          get nodes() { throw Error('content read') },
        }),
      }
      const h = React.createElement
      const global = {
        useSessions: select => select({ byId: bare ? {} : {
          [selected]: { id: selected, retainedBy: {mainView: 1} },
        } }),
        useSessionStatus: props.useSessionStatus,
      }
      ReactDOM.flushSync(() => root.render(h(React.Fragment, null,
          h('div', { id: 'overlay', style: {
            position:'absolute', inset:0, pointerEvents:'none', imageRendering:'pixelated',
          } },
          h(entries['shell.overlay'], { key: remount, ...global })),
        h('div', { id: 'dock' }, bare ? null : h(entries['conversation.composer.dock'], props)))))
    }
    // Compare all painted pixels with independently cropped tiles. Blending
    // a previous head over a new pose, even for one tick, is a failure.
    const start = {
      Idle: 0, ThinkingIn: 150, Thinking: 168, ThinkingOut: 243, WorkIn: 257, Working: 265,
      WorkOut: 297, WaitingIn: 305, Waiting: 320, WaitingOut: 395, Done: 408, Error: 468,
      WorkLand: 538, Groove: 546, Listen: 578, Rub: 632, Peekaboo: 698, FoxtailIdle: 776,
    }
    const scratch = document.createElement('canvas')
    scratch.width = 128
    scratch.height = 156
    const ctx = scratch.getContext('2d')
    const draw = CanvasRenderingContext2D.prototype.drawImage
    const words = c => new Uint32Array(c.getImageData(0, 0, 128, 156).data.buffer)
    // Chromium may round the first GPU readback and subsequent CPU reads
    // differently when unpremultiplying translucent pixels. Compare the
    // actual premultiplied canvas bytes, requiring exactly equal alpha.
    const samePixel = (a, b) => {
      if (a === b) return true
      const alpha = a >>> 24
      if (alpha !== (b >>> 24)) return false
      for (const shift of [0, 8, 16]) {
        const l = (a >>> shift) & 255, r = (b >>> shift) & 255
        if (Math.abs(l - r) > 1 || Math.round(l * alpha / 255) !== Math.round(r * alpha / 255)) return false
      }
      return true
    }
    window.trace = []
    window.cells = new Set()
    CanvasRenderingContext2D.prototype.drawImage = function (...args) {
      draw.apply(this, args)
      if (!this.canvas.matches('canvas[data-daimao]')) return
      const now = performance.now()
      const compare = () => {
        // Reduced motion may redraw within this task. Read frame and pixels together.
        const { clip, frame } = this.canvas.dataset
        const i = start[clip] + Number(frame) - 1
        if (window.fast && clip !== 'FoxtailIdle' && cells.has(i)) return
        ctx.clearRect(0, 0, 128, 156)
        draw.call(ctx, reference, i%32*128, Math.floor(i/32)*156, 128, 156, 0, 0, 128, 156)
        const pixels = words(ctx)
        const actual = words(this)
        const different = actual.filter((v, j) => !samePixel(v, pixels[j])).length
        trace.push({ clip, frame: Number(frame), now, different,
          opaque: actual.filter(v => v >= 0xff000000).length,
          matches: Number.isInteger(i) && different === 0 })
        cells.add(i)
      }
      if (window.fast) compare()
      else queueMicrotask(compare)
    }
  }, sheet.toString('base64'))
  await page.addScriptTag({ content: source })
  const show = state => page.evaluate(state => show(state), state)
  const expectClip = async (clip, n = 1) => {
    await page.waitForFunction(([clip, n]) => {
      const c = document.querySelector('#overlay > canvas')
      return c?.dataset.clip === clip && +c.dataset.frame >= n
    }, [clip, n])
  }
  await show({ bare: true })
  await page.locator('canvas').waitFor({ state: 'visible' })
  assert.equal(await page.locator('canvas').evaluate(c => getComputedStyle(c).imageRendering), 'auto',
    'keep fractional and high-DPI zoom smooth even if the host sets a pixel art style')
  const hz = await page.evaluate(() => new Promise(resolve => {
    const c = document.querySelector('canvas')
    const ctx = c.getContext('2d')
    let last
    const start = performance.now() + 220 // Skip any mount animation.
    let changes = 0
    const sample = now => {
      if (now < start) return requestAnimationFrame(sample)
      const pixels = new Uint32Array(ctx.getImageData(0, 0, c.width, c.height).data.buffer)
      if (last && pixels.some((v, i) => v !== last[i])) changes++
      last = pixels
      if (now - start >= 1100) resolve(changes * 1000 / (now - start))
      else requestAnimationFrame(sample)
    }
    requestAnimationFrame(sample)
  }))
  t.diagnostic(`Idle: ${hz.toFixed(2)} visible changes per second`)
  assert.ok(hz > 26 && hz <= 32, 'idle must play the original 30 fps motion')
  assert.equal(await page.locator('#dock').evaluate(el => el.clientHeight), 0)
  await show({ reason: 'completed' })
  await expectClip('Idle', 48)
  const box = await page.locator('canvas').boundingBox()
  assert.ok(box.height >= 40)
  assert.equal(await page.evaluate(({ x, y }) => document.elementFromPoint(x+10, y+10).tagName === 'CANVAS', box), false)
  await page.locator('input').fill('offline')
  await show({ turn: 2, running: true })
  await expectClip('Thinking', 25)
  await show({ turn: 2, running: true, tool: true })
  await expectClip('Groove', 5)
  await expectClip('Working')
  await expectClip('Groove', 5)
  await show({ turn: 2, running: true, tool: true, waiting: true })
  await expectClip('Waiting', 20)
  await show({ turn: 2, reason: 'completed' })
  await expectClip('Done')
  await expectClip('Idle')
  const trace = await page.evaluate(() => window.trace)
  assert.deepEqual(trace.filter(s => !s.matches).slice(0, 3), [])
  const sequence = trace.filter((s, i) => s.clip !== trace[i-1]?.clip).map(s => s.clip)
  assert.deepEqual(sequence, [
    'Idle', 'ThinkingIn', 'Thinking', 'ThinkingOut', 'WorkIn', 'Working', 'Groove', 'Working', 'Groove', 'WorkOut',
    'WaitingIn', 'Waiting', 'WaitingOut', 'Done', 'Idle',
  ])
  const frames = clip => trace.filter(f => f.clip === clip).map(f => f.frame)
  for (const [clip, count] of Object.entries({
    ThinkingIn: 18, ThinkingOut: 14, WorkIn: 8, WorkOut: 8, WaitingIn: 15, WaitingOut: 13, Done: 60,
  })) assert.deepEqual(frames(clip), Array.from({length: count}, (_, i) => i + 1), clip)
  assert.deepEqual(frames('Idle').slice(46, 55), [47, 48, 49, 50, 51, 52, 53, 54, 55])
  assert.deepEqual(frames('Working'), Array.from({length: 128}, (_, i) => i % 32 + 1))
  assert.deepEqual(frames('Groove'), Array.from({length: 48}, (_, i) => i % 32 + 1))
  const gaps = trace.slice(1).map((f, i) => f.now - trace[i].now).sort((a,b) => a-b)
  t.diagnostic(`${trace.length} frames, ${1000*gaps.length/(trace.at(-1).now-trace[0].now)} fps, ` +
    `p95 ${gaps[Math.floor(gaps.length*.95)].toFixed(1)} ms, max ${gaps.at(-1).toFixed(1)} ms`)
  await show({ turn: 3, running: true })
  await expectClip('Thinking')
  await show({ turn: 3, reason: 'error' })
  await expectClip('Error')
  await show({ turn: 4, running: true })
  await expectClip('Thinking')
  await show({ turn: 4, reason: 'aborted' })
  await expectClip('Idle')
  await show({ turn: 5, running: true })
  await expectClip('Thinking')
  await show({ sessionId: 'b', turn: 5, reason: 'completed' })
  await expectClip('Idle')
  await show({ sessionId: 'a', selected: 'b', turn: 6, running: true })
  await expectClip('Idle')
  assert.equal(await page.locator('canvas').count(), 1)
  assert.equal(await page.locator('#dock').evaluate(el => el.clientHeight), 0)
  assert.equal(await page.evaluate(() => bitmaps.length), 1)
  assert.equal(await page.evaluate(() => document.activeElement.value), 'offline')
  assert.deepEqual(await page.evaluate(() => window.trace.filter(s => !s.matches).slice(0, 3)), [])
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await show({ turn: 7, running: true, tool: true })
  await expectClip('Working')
  const still = await page.locator('canvas').evaluate(c => c.toDataURL())
  await page.evaluate(() => new Promise(resolve => setTimeout(resolve, 240)))
  assert.equal(await page.locator('canvas').evaluate(c => c.toDataURL()), still)
  await page.emulateMedia({ reducedMotion: 'no-preference' })
  await page.locator('button').click()
  await show({ bare: true })
  await expectClip('Idle')
  // Drive minutes of idle motion in single-frame steps; leave React's real
  // outcome timeout running while the canvas is suspended.
  await page.evaluate(() => {
    window.fast = true
    window.raf = window.requestAnimationFrame
    window.requestAnimationFrame = callback => { window.advance = callback; return 0 }
    Math.random = () => 0
    show({ remount: 2 })
  })
  await page.waitForFunction(() => !!window.advance, null, { polling: 50 })
  const idle = await page.evaluate(() => {
    const c = document.querySelector('canvas')
    let now = performance.now()
    window.step = () => {
      advance(now += 34)
      return `${c.dataset.clip}:${c.dataset.frame}`
    }
    const samples = []
    for (let i = 0; i < 8; i++) {
      // Without the boundary exclusion the last choice would repeat here.
      if (i === 4) Math.random = () => 0.99
      let count = 0
      while (c.dataset.clip === 'Idle' && count < 1350) {
        if (+c.dataset.frame !== count % 150 + 1) throw Error('interrupted breath')
        step()
        count++
      }
      const clip = c.dataset.clip
      const frames = []
      while (c.dataset.clip === clip && clip !== 'Idle' && frames.length < 145) {
        frames.push(+c.dataset.frame)
        step()
      }
      samples.push({ count, clip, frames })
    }
    return samples
  })
  const height = await page.evaluate(() => bitmaps.find(bitmap => bitmap.width).height)
  const lengths = { Listen: 54, Rub: 66, Peekaboo: 78, FoxtailIdle: { 4056: 56, 4524: 144 }[height] }
  for (const [i, { count, clip, frames }] of idle.entries()) {
    assert.ok(count >= 750 && count <= 1350 && count % 150 === 0)
    assert.ok(clip in lengths)
    assert.notEqual(clip, idle[i - 1]?.clip)
    assert.deepEqual(frames, Array.from({ length: lengths[clip] }, (_, j) => j + 1))
  }
  for (const start of [0, 4]) {
    assert.deepEqual(idle.slice(start, start + 4).map(s => s.clip).sort(), Object.keys(lengths).sort())
  }
  assert.equal(await page.evaluate(() => trace.filter(s => s.clip === 'FoxtailIdle' && s.matches && s.opaque).length),
    2 * lengths.FoxtailIdle)
  const variation = await page.evaluate(() => {
    const c = document.querySelector('canvas')
    for (let n = 0; n < 1350 && c.dataset.clip === 'Idle'; n++) step()
    show({ remount: 2, running: true })
    show({ remount: 2, reason: 'completed' })
    return c.dataset.clip
  })
  const canvas = page.locator('canvas')
  assert.equal(await canvas.getAttribute('data-daimao'), 'done')
  await page.waitForFunction(() => document.querySelector('canvas').dataset.daimao === 'idle', null, { polling: 50 })
  const resumed = await page.evaluate(n => {
    return Array.from({ length: n + 60 }, () => step())
  }, lengths[variation])
  assert.deepEqual(resumed, [
    ...Array.from({ length: lengths[variation] - 1 }, (_, j) => `${variation}:${j + 2}`),
    ...Array.from({ length: 60 }, (_, j) => `Done:${j + 1}`), 'Idle:1',
  ])
  // The real-time run stops during Groove. Stop on the other foot here:
  // request a question at Working:6, finish the half-step and land before waiting.
  const film = (...takes) => takes.flatMap(([name, count]) =>
    Array.from({ length: count }, (_, i) => `${name}:${i + 1}`))
  const take = async (state, expected) => {
    await show({ remount: 2, turn: 8, running: true, ...state })
    const frames = await page.evaluate(n => Array.from({ length: n }, () => step()), expected.length)
    assert.deepEqual(frames, expected)
  }
  await take({}, film(['ThinkingIn', 18], ['Thinking', 75]))
  await take({ tool: true }, film(['ThinkingOut', 14], ['WorkIn', 8], ['Working', 6]))
  // A one-tick wait is gone before the foot plant; both laps still count.
  await take({ tool: true, waiting: true }, ['Working:7'])
  await take({ tool: true }, film(['Working', 32], ['Working', 32], ['Groove', 32], ['Working', 6]).slice(7))
  await take({ tool: true, waiting: true }, [
    ...film(['Working', 16]).slice(6),
    ...film(['WorkLand', 8], ['WaitingIn', 15], ['Waiting', 75]),
  ])
  await take({ running: false, reason: 'error' }, film(['WaitingOut', 13], ['Error', 70], ['Idle', 1]))
  const painted = await page.evaluate(() => [...cells].sort((a, b) => a - b))
  assert.deepEqual(painted, Array.from({ length: 776 + lengths.FoxtailIdle }, (_, i) => i))
  assert.deepEqual(await page.evaluate(() => trace.filter(s => !s.matches || !s.opaque).slice(0, 3)), [])
  t.diagnostic(`${painted.length} cells checked against the atlas`)
  // Never transfer an unplayed result to another turn or session.
  for (const next of [{ turn: 3 }, { sessionId: 'b', turn: 2 }]) {
    await show({ remount: 2, turn: 2, running: true })
    await show({ remount: 2, turn: 2, reason: 'completed' })
    assert.equal(await canvas.getAttribute('data-daimao'), 'done')
    await show({ remount: 2, ...next })
    assert.equal(await canvas.getAttribute('data-daimao'), 'idle')
    assert.match(await page.evaluate(() => step()), /^Idle:/)
  }
  await page.evaluate(() => {
    window.requestAnimationFrame = raf
    window.fast = false
  })
  await page.evaluate(() => { window.holdDecode = true })
  await show({ sessionId: 'late', running: true, remount: 1 })
  await page.waitForFunction(() => window.releaseDecode !== undefined)
  await page.evaluate(() => dispose())
  await page.evaluate(() => releaseDecode())
  await page.waitForFunction(() => bitmaps.length > 0 && bitmaps.every(bitmap => !bitmap.width))
  assert.equal(await page.evaluate(() => timers.size), 0)
  assert.equal(await page.locator('canvas').count(), 0)
  assert.deepEqual(errors, [])
})
