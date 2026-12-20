// Opt-in: a real local web profile, authenticated through the CLI's own launch URL.
import assert from 'node:assert/strict'
import { execFile, spawn } from 'node:child_process'
import { once } from 'node:events'
import { copyFile, mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { createServer } from 'node:http'
import { createRequire } from 'node:module'
import { homedir, tmpdir } from 'node:os'
import { dirname, join, resolve } from 'node:path'
import { createInterface } from 'node:readline'
import test from 'node:test'
import { fileURLToPath } from 'node:url'
import { promisify } from 'node:util'

const modules = process.env.DAIMAO_UI_MODULES
const command = fileURLToPath(new URL('../../bin/daimao', import.meta.url))
const cleaned = text => text.replace(/https?:\/\/\S+/g, '[URL]').slice(-800)

// A loopback model and a test-only Cordis tool. The host owns the agent loop,
// tool dispatch and question card. No shell commands, accounts or real prompts.
async function provider(t, custom) {
  const pending = []
  let release
  const server = createServer(async (request, response) => {
    if (request.url === '/hold') {
      release = () => response.writeHead(200).end('ok')
      return
    }
    let body = ''
    for await (const chunk of request) body += chunk
    const route = custom ? request.url === '/v1/chat/completions' : request.url.includes('/messages')
    if (!body || !route) {
      response.writeHead(404).end()
      return
    }
    const data = JSON.parse(body)
    if (custom && (data.model !== 'local-chat' || request.headers.authorization !== 'Bearer fixture')) {
      response.writeHead(401).end()
      return
    }
    const reply = (name, input) => {
      if (custom) {
        const delta = name ? { role: 'assistant', tool_calls: [{
          index: 0, type: 'function', id: `test-${name}`,
          function: { name, arguments: JSON.stringify(input) },
        }] } : { role: 'assistant', content: 'Local response' }
        response.writeHead(200, { 'content-type': 'text/event-stream' })
        for (const [part, reason] of [[delta, null], [{}, name ? 'tool_calls' : 'stop']]) {
          const event = { choices: [{ index: 0, delta: part, finish_reason: reason }] }
          response.write(`data: ${JSON.stringify(event)}\n\n`)
        }
        response.end('data: [DONE]\n\n')
        return
      }
      const block = name ? { type: 'tool_use', name, id: `test-${name}`, input: {} }
        : { type: 'text', text: 'Local response' }
      response.writeHead(200, { 'content-type': 'text/event-stream' })
      for (const event of [
        { type: 'message_start', message: {
          id: 'local-turn', model: 'local', usage: { input_tokens: 3, output_tokens: 0 } } },
        { type: 'content_block_start', index: 0, content_block: block },
        ...(name ? [{ type: 'content_block_delta', index: 0, delta: {
          type: 'input_json_delta', partial_json: JSON.stringify(input),
        } }] : []),
        { type: 'content_block_stop', index: 0 },
        { type: 'message_delta', delta: { stop_reason: name ? 'tool_use' : 'end_turn' },
          usage: { output_tokens: 2 } },
        { type: 'message_stop' },
      ]) response.write(`data: ${JSON.stringify(event)}\n\n`)
      response.end()
    }
    if (!data.tools?.length) return reply()
    const refuse = () => {
      response.writeHead(400, { 'content-type': 'application/json' })
      response.end(JSON.stringify({
        type: 'error', error: { type: 'invalid_request_error', message: 'Offline refusal' },
      }))
    }
    pending.push({ reply, refuse, messages: data.messages, stream: data.stream })
  })
  server.listen(0, '127.0.0.1')
  await once(server, 'listening')
  t.after(() => { server.close(); server.closeAllConnections() })
  return {
    url: `http://127.0.0.1:${server.address().port}`, pending,
    async release() {
      await t.waitFor(() => assert.ok(release), { timeout: 3000 })
      release()
    },
    async nextRequest() {
      await t.waitFor(() => assert.equal(pending.length, 1), { timeout: 8000 })
      const request = pending.shift()
      if (custom) {
        assert.equal(request.stream, true)
        // The Harness can append context messages after the user's own text.
        assert.ok(request.messages.some(m => m.role === 'user' && JSON.stringify(m.content).includes('Offline test')))
      }
      return request
    },
    async reply(...args) {
      const request = await this.nextRequest()
      if (custom && !args.length) {
        assert.ok(request.messages.some(m => m.role === 'tool' && JSON.stringify(m.content).includes('Test blue')))
      }
      request.reply(...args)
    },
  }
}

async function fixture(profile, url, custom) {
  await mkdir(profile, { recursive: true })
  const port = Number(new URL(url).port)
  await copyFile(new URL('./dsh-pause.mjs', import.meta.url), join(profile, 'pause.mjs'))
  await writeFile(join(profile, 'cordis.patch.yml'), JSON.stringify([
    { insert: [{ id: 'pause', name: './pause.mjs', config: { port } }] },
  ]))
  if (custom) {
    const home = dirname(dirname(profile))
    await writeFile(join(home, '.credentials.yaml'), 'version: 1\nrefs:\n  LOCAL_API_KEY: fixture\n', { mode: 0o600 })
    await writeFile(join(home, 'cordis.patch.yml'), JSON.stringify([
      { id: 'llm-pi-ai', config: { providers: { 'local-gateway': {
        apiKeyEnv: 'LOCAL_API_KEY', api: 'openai-completions', baseURL: `${url}/v1`,
        models: [{ id: 'local-chat', name: 'Local Chat', input: ['text'], contextWindow: 131072, maxTokens: 8192 }],
      } } } },
      { id: 'agent-default-model', config: { provider: 'local-gateway', model: 'local-chat' } },
    ]))
  }
}

// The two views follow different clocks. Hold the provider at each checkpoint
// until both have drawn the expected action for this turn.
function companion(t, env, album) {
  const probe = fileURLToPath(new URL('./dsh_companion.py', import.meta.url))
  const child = spawn('xvfb-run', [
    '-a', '-s', '-screen 0 1280x960x24 -nolisten tcp',
    'dbus-run-session', '--', 'python3', '-IB', probe, album, join(homedir(), '.local/share/daimao/gtk'),
  ], { cwd: env.HOME, env, stdio: ['pipe', 'pipe', 'pipe'] })
  const closed = once(child, 'close')
  const painted = []
  let errors = ''
  child.stderr.setEncoding('utf8').on('data', text => { errors = (errors + text).slice(-800) })
  createInterface({ input: child.stdout }).on('line', line => painted.push(line))
  return {
    async expect(serial, clip, label) {
      const target = JSON.stringify([serial, clip, label])
      try {
        await t.waitFor(() => assert.ok(painted.includes(target) || child.exitCode !== null), { timeout: 7000 })
      } catch {
        throw new Error(`GTK missed ${target}: ${painted.join(', ')}`)
      }
      assert.ok(painted.includes(target), `GTK stopped: ${cleaned(errors)}`)
      return painted.splice(0, painted.indexOf(target) + 1).map(line => JSON.parse(line))
    },
    async close() {
      child.stdin.end()
      assert.deepEqual(await closed, [0, null], cleaned(errors))
    },
  }
}

async function openWorkspace(page, root, custom) {
  const workspace = join(root, 'workspace')
  await mkdir(workspace)
  const input = page.locator('[data-composer-input][contenteditable="true"]').first()
  if (!(await input.isVisible())) {
    await page.getByRole('textbox', { name: 'Choose workspace' }).click()
    const picker = page.getByRole('dialog', { name: 'Select Workspace Directory' })
    await picker.getByRole('button', { name: 'Edit path' }).click()
    const path = picker.getByRole('textbox', { name: 'Edit path' })
    await path.fill(workspace)
    await path.press('Enter')
    await picker.getByRole('button', { name: 'Open', exact: true }).click()
  }
  await page.getByRole('dialog').first().waitFor({ state: 'hidden' })
  if (custom) await page.getByText('Local Chat', { exact: true }).first().waitFor()
  return input
}

async function visiblePose(page, clip, state = clip.toLowerCase()) {
  const canvas = page.locator(`canvas[data-daimao="${state}"][data-clip="${clip}"]`)
  await canvas.waitFor({ state: 'visible', timeout: 7500 })
  // A transparent canvas can have a visible bounding box and a correct label.
  const opaque = await canvas.evaluate(c => {
    const pixels = c.getContext('2d').getImageData(0, 0, c.width, c.height).data
    return pixels.filter((v, i) => i % 4 === 3 && v === 255).length
  })
  assert.ok(opaque > 1000, `${clip}: only ${opaque} opaque pixels`)
}

async function firstTurn(page, input, local, key, gtk) {
  await input.fill('Offline test')
  await input.press('Enter')
  const pet = async (clip, state = clip.toLowerCase()) => {
    await visiblePose(page, clip, state)
    const labels = { thinking: '处理中', working: '正在执行', waiting: '等待回答', done: '本轮已完成' }
    await gtk?.expect(1, clip, state === 'idle' ? '' : `DSH · ${labels[state]}`)
    if (process.env.DAIMAO_UI_PROOF) {
      await page.screenshot({ path: join(process.env.DAIMAO_UI_PROOF, `${key}-${clip.toLowerCase()}.png`) })
    }
  }
  await pet('Thinking')
  await local.reply('fixture_pause', {})
  await pet('Working')
  await pet('Groove', 'working')
  await local.release()
  await local.reply('ask_user_question', { questions: [{
    id: 'color', question: 'Select a test color', options: [{ label: 'Test blue' }, { label: 'Test red' }],
  }] })
  const blue = page.getByRole('radio', { name: /Test blue/ })
  await blue.waitFor({ state: 'visible' })
  await pet('Waiting')
  await blue.click()
  await page.getByRole('button', { name: /^submit$/i }).click()
  await pet('Thinking')
  await local.reply()
  await pet('Done')
  await page.getByText('Local response', { exact: true }).first().waitFor()
  await pet('Idle')
  return 'Idle → Thinking → Working → Groove → Waiting → Thinking → Done → Idle'
}

async function recovery(page, input, local, key, gtk) {
  const canvas = page.locator('canvas[data-daimao]')
  // A wrong result could finish before the next Idle assertion. Record both
  // the requested state and the action actually shown, including during Stop.
  const trace = await canvas.evaluateHandle(c => {
    const states = new Set(), clips = new Set()
    const observer = new MutationObserver(() => {
      states.add(c.dataset.daimao)
      clips.add(c.dataset.clip)
    })
    observer.observe(c, { attributes: true, attributeFilter: ['data-daimao', 'data-clip'] })
    return () => {
      const result = [[...states], [...clips]]
      states.clear()
      clips.clear()
      return result
    }
  })
  // Every accepted turn advances the GTK celebration cycle, even a failed one.
  for (const [serial, web, native, label] of [
    [1, 'Error', 'Error', '本轮出错'],
    [2, 'Done', 'Clear', '本轮已完成'],
    [3, null, null, '已中断'],
    [4, 'Done', 'Photo', '本轮已完成'],
  ]) {
    await input.fill(`Offline test ${serial}`)
    await input.press('Enter')
    const request = await local.nextRequest()
    await visiblePose(page, 'Thinking')
    await gtk?.expect(serial, 'Thinking', 'DSH · 处理中')
    if (serial === 1) request.refuse()
    else if (serial === 3) await page.getByRole('button', { name: /^stop(?: generating)?$/i }).click()
    else request.reply()
    if (web) await visiblePose(page, web)
    if (web === 'Done') await page.getByText('Local response', { exact: true }).nth(serial / 2 - 1).waitFor()
    if (process.env.DAIMAO_UI_PROOF && web) {
      await canvas.screenshot({ path: join(process.env.DAIMAO_UI_PROOF, `${key}-${serial}-${web}.png`) })
    }
    await visiblePose(page, 'Idle')
    const [states, clips] = await trace.evaluate(read => read())
    assert.deepEqual(states.filter(s => ['done', 'error', 'waiting'].includes(s)), web ? [web.toLowerCase()] : [])
    assert.deepEqual(clips.filter(c => ['Done', 'Error'].includes(c)), web ? [web] : [])
    if (gtk) {
      const rows = await gtk.expect(serial, 'Idle', '')
      assert.ok(rows.every(([id]) => id === serial))
      const actions = rows.map(([, clip]) => clip).filter(c => ['Done', 'Error', 'Clear', 'Photo'].includes(c))
      assert.deepEqual([...new Set(actions)], native ? [native] : [])
      const labels = rows.map(([, , text]) => text).filter(s => s && s !== 'DSH · 处理中')
      assert.deepEqual([...new Set(labels)], [`DSH · ${label}`])
    }
  }
  return 'refusal → idle → success → idle → cancellation → idle → success → idle'
}

function clientTest(key, bin, custom, title, scenario) {
  const label = (custom ? `${key}-custom` : key) + (scenario === recovery ? '-recovery' : '')
  test(`Daimao ${title} (${label})`, {
    skip: !(modules && process.env[key] && process.env.DAIMAO_UI_CHROMIUM),
    timeout: 65000,
  }, async t => {
    const { chromium } = createRequire(`${modules}/../package.json`)('playwright')
    const cli = resolve(process.env[key], bin)
    const version = JSON.parse(await readFile(resolve(dirname(cli), '../package.json'))).version
    t.diagnostic(`DSH ${version}`)
    const root = await mkdtemp(join(tmpdir(), 'dm-ui-'))
    t.after(() => rm(root, { recursive: true, force: true }))
    const local = await provider(t, custom)
    const album = process.env.DAIMAO_DSH_GTK_ALBUM && resolve(process.env.DAIMAO_DSH_GTK_ALBUM)
    const env = {
      PATH: `${dirname(process.execPath)}:/usr/bin:/bin`, HOME: root, LANG: 'C.UTF-8',
      DSH_HOME: join(root, '.dsh'), DSH_AGENTS_HOME: join(root, '.agents'), TMPDIR: root,
      XDG_RUNTIME_DIR: root, DSH_TELEMETRY_DISABLED: '1', NODE_USE_ENV_PROXY: '1',
      HTTP_PROXY: 'http://127.0.0.1:1', HTTPS_PROXY: 'http://127.0.0.1:1', NO_PROXY: '127.0.0.1,localhost',
    }
    await mkdir(join(root, 'Documents'))
    await mkdir(join(root, '.config'))
    await writeFile(join(root, '.config/user-dirs.dirs'), 'XDG_DOCUMENTS_DIR="$HOME/Documents"\n')
    await fixture(join(env.DSH_HOME, 'profiles/web'), local.url, custom)
    for (const target of ['dsh', 'dsh-ui']) {
      const args = ['install', target]
      if (album) args.push('--assets', album)
      await promisify(execFile)(command, args, { cwd: root, env })
    }
    const child = spawn(command, ['dsh-web', '--cli', cli, '--no-open'], {
      cwd: root, env: custom ? env : { ...env, DEEPSEEK_API_KEY: 'fixture', DEEPSEEK_BASE_URL: local.url },
      stdio: ['ignore', 'pipe', 'pipe'],
    })
    const closed = once(child, 'close')
    let output = ''
    for (const stream of [child.stdout, child.stderr]) {
      stream.setEncoding('utf8').on('data', text => { output = (output + text).slice(-16384) })
    }
    let browser
    try {
      const launch = () => /dsh web: (http:\/\/127\.0\.0\.1:\d+\/\?token=[\w-]+)/.exec(output)?.[1]
      await t.waitFor(() => { assert.ok(launch() || child.exitCode !== null) }, { timeout: 20000 })
      assert.ok(launch(), `No local launch URL: ${cleaned(output)}`)
      const origin = new URL(launch()).origin
      browser = await chromium.launch({
        headless: true, chromiumSandbox: true, executablePath: process.env.DAIMAO_UI_CHROMIUM,
        env, args: ['--disable-background-networking', '--proxy-server=http://127.0.0.1:1'],
      })
      const page = await browser.newPage({ locale: 'en-US', viewport: { width: 1280, height: 820 } })
      await page.route('**/*', route => new URL(route.request().url()).origin === origin
        ? route.continue() : route.abort())
      const errors = []
      page.on('pageerror', e => errors.push(cleaned(e.message)))
      let fetched = false
      page.on('response', res => { if (res.ok() && res.url().includes('dsh-plugin-daimao-ui')) fetched = true })
      page.setDefaultTimeout(12000)
      try {
        await page.goto(launch())
        await page.locator('[data-shell-overlay]').waitFor({ state: 'attached' })
        const notice = page.getByRole('button', { name: 'Continue', exact: true })
        if (await notice.waitFor({ state: 'visible', timeout: 2000 }).then(() => true, () => false)) {
          await notice.click()
          await notice.waitFor({ state: 'hidden' })
        }
        assert.ok(fetched, 'Cordis did not deliver the client bundle')
        const pet = page.locator('canvas[data-daimao]')
        await pet.waitFor({ state: 'visible', timeout: 5000 })
        assert.equal(await pet.count(), 1)
        assert.equal(await pet.getAttribute('data-daimao'), 'idle')
        const stamp = await pet.evaluate(c => c.toDataURL())
        await page.waitForFunction(old => {
          const c = document.querySelector('canvas[data-daimao]')
          const rect = c.getBoundingClientRect()
          const pixels = c.getContext('2d').getImageData(0, 0, c.width, c.height).data
          return c.toDataURL() !== old && pixels.filter((v, i) => i%4 === 3 && v === 255).length > 1000
            && rect.width >= 64 && rect.width <= 124 && rect.height >= 64 && rect.top >= 0 && rect.left >= 0
            && rect.right <= innerWidth && rect.bottom <= innerHeight
            && getComputedStyle(c).pointerEvents === 'none'
            && document.elementFromPoint(rect.x+rect.width/2, rect.y+rect.height/2) !== c
        }, stamp)
        const gtk = album ? companion(t, env, album) : null
        try {
          const input = await openWorkspace(page, root, custom)
          await gtk?.expect(0, 'Idle', '')
          const actions = await scenario(page, input, local, label, gtk)
          if (gtk) t.diagnostic(`Web and GTK: ${actions}`)
          await input.fill('Unsent draft')
          assert.ok(await input.evaluate(e => e.contains(document.activeElement) && e.textContent.includes('Unsent draft')))
        } finally {
          await gtk?.close()
        }
        assert.deepEqual(errors, [])
      } catch (error) {
        t.diagnostic(`Plugin fetched: ${fetched}, page errors: ${JSON.stringify(errors)}, local requests: ${local.pending.length}`)
        throw new Error(cleaned(error.message))
      } finally {
        if (process.env.DAIMAO_UI_PROOF) {
          await page.screenshot({ path: join(process.env.DAIMAO_UI_PROOF, `${label}.png`) })
        }
      }
    } finally {
      await browser?.close()
      if (child.exitCode === null) child.kill('SIGTERM')
      const timer = setTimeout(() => child.kill('SIGKILL'), 5000)
      try { await closed } finally { clearTimeout(timer) }
    }
  })
}

for (const [key, bin, custom] of [
  ['DSH_SOURCE', 'apps/cli/lib/bin.js'],
  ['DSH_CLI_MODULES', '@deepseek-ai/dsh/lib/bin.js'],
  ['DSH_CLI_MODULES', '@deepseek-ai/dsh/lib/bin.js', true],
]) {
  clientTest(key, bin, custom, 'visible on launch and follows a local turn', firstTurn)
  clientTest(key, bin, custom, 'recovers after a refusal and a cancellation', recovery)
}
