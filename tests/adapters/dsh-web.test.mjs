import test from 'node:test'
import assert from 'node:assert/strict'
import { execFile, spawn } from 'node:child_process'
import { once } from 'node:events'
import { chmod, cp, mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { createServer } from 'node:net'
import { dirname, join, resolve } from 'node:path'
import { tmpdir } from 'node:os'
import { pathToFileURL } from 'node:url'
import { promisify } from 'node:util'

// This separate, temporary Cordis plugin only drives the host's own session service.
// It has no access to the observer's callbacks or its transport.
const probe = `
import { existsSync } from 'node:fs'
export const inject = ['loader', 'sessions', 'webApp', 'agentLoop']
export function apply(ctx) {
  ctx.loader.await().then(async () => {
    const url = new URL(ctx.webApp.getAdvertisedUrl())
    if (url.hostname !== '127.0.0.1') throw Error('unexpected bind address')
    const response = await fetch(url.origin, { redirect: 'manual' })
    console.log('probe-http:', response.status)
    await response.body?.cancel()
    const s = ctx.sessions.prepare('daimao-smoke')
    const detach = ctx.sessions.enter(s)
    ctx.sessions.announce(s)
    try {
      console.log('first-seq:', s.snapshotEvents().length)
      s.append('turn/start', { turn: 1 })
      s.append('step/start', { turn: 1, step: 1 })
      s.append('approval/asked', { id: 'a', toolName: 'private' })
      s.append('approval/decided', { id: 'a', outcome: 'rejected' })
      s.append('step/end', { turn: 1, step: 1 })
      s.append('turn/end', { turn: 1, reason: { kind: 'completed' } })
    } finally { detach() }
    ctx.on('agent/pre-step', async () => ({ kind: 'reject' }), { prepend: true })
    const agent = await ctx.agentLoop.create('offline-agent', { provider: 'offline', model: 'offline' }, { cwd: process.cwd() })
    agent.followup({
      id: crypto.randomUUID(), role: 'user', source: { kind: 'user' },
      content: [{ type: 'text', text: 'offline smoke' }],
    })
    await agent.whenIdle()
    const log = agent.session.snapshotEvents()
    const start = log.find(e => e.type === 'turn/start')
    const end = log.find(e => e.type === 'turn/end')
    if (!start || end?.data.reason.kind !== 'blocked' || log.some(e => e.type === 'step/start')) {
      throw Error('offline pre-step rejection failed')
    }
    console.log('blocked-seq:', start.seq, end.seq)
    console.log('probe-done')
  }).catch(error => { console.error('probe failed:', error.message); process.exitCode = 1 })
  const stop = setInterval(() => {
    if (!existsSync('stop')) return
    clearInterval(stop)
    process.emit('SIGTERM')
  }, 50)
}
`

async function installOverlay(profile) {
  const { stdout } = await promisify(execFile)('python3', ['-B', '-c', `
from pathlib import Path
import sys
from daimao.dsh import install
print(install(Path(sys.argv[1]))["patch"])
`, profile], { cwd: new URL('../../', import.meta.url) })
  const patch = stdout.trimEnd()
  assert.equal(patch, join(profile, 'dsh-plugin-daimao/cordis.patch.yml'))
  assert.match(await readFile(patch, 'utf8'), /^\s*name: \.\/index\.js\s*$/m)
  return ['--patch', patch]
}

function webTest(key, bin, mode) {
  test(`isolated native Web profile (${key}, ${mode})`, { skip: !process.env[key], timeout: 45000 }, async t => {
    const base = resolve(process.env[key])
    const version = JSON.parse(await readFile(join(base, dirname(bin), '../package.json'), 'utf8')).version
    t.diagnostic(`DSH ${version}`)
    const root = await mkdtemp(resolve(tmpdir(), 'dm-web-'))
    t.after(() => rm(root, { recursive: true, force: true }))
    const profile = join(root, 'home/profiles/web')
    await mkdir(profile, { recursive: true })
    const bundles = ['@deepseek-ai/dsh-base', '@deepseek-ai/dsh-web-app']
    const dependencies = {}
    if (mode === 'bundle') {
      const plugin = 'dsh-plugin-daimao'
      const installed = join(profile, 'node_modules', plugin)
      await cp(new URL('../../adapters/dsh/', import.meta.url), installed, { recursive: true })
      const manifest = JSON.parse(await readFile(join(installed, 'package.json'), 'utf8'))
      assert.equal(manifest.name, plugin)
      dependencies[plugin] = manifest.version
      bundles.push(plugin)
    }
    await writeFile(join(profile, 'package.json'), JSON.stringify({ private: true, dependencies, dsh: { profile: { bundles } } }))
    await writeFile(join(root, 'probe.mjs'), probe)
    await writeFile(join(profile, 'cordis.patch.yml'), JSON.stringify([
      { insert: [{ id: 'offline-test', name: pathToFileURL(join(root, 'probe.mjs')).href }] },
    ]))
    const patchArgs = mode === 'install --patch' ? await installOverlay(profile) : []
    const socketPath = join(root, 'daimao/events.sock')
    await mkdir(join(root, 'daimao'), { mode: 0o700 })
    const frames = []
    const server = createServer(socket => {
      let line = ''
      socket.setEncoding('utf8')
      socket.on('data', chunk => { line += chunk })
      socket.on('end', () => frames.push(line))
    })
    server.listen(socketPath)
    await once(server, 'listening')
    t.after(() => server.close())
    await chmod(socketPath, 0o600)

    // Fail closed if user namespaces or Bubblewrap are unavailable.
    const child = spawn('bwrap', [
      '--unshare-all', '--die-with-parent', '--new-session',
      '--ro-bind', '/usr', '/usr', '--symlink', 'usr/bin', '/bin',
      '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib64', '/lib64',
      '--dev', '/dev', '--proc', '/proc', '--tmpfs', '/tmp',
      '--ro-bind', process.execPath, '/bin-local/node',
      '--ro-bind', base, '/opt/dsh', '--bind', root, root,
      '--chdir', root, '--', '/bin-local/node', `/opt/dsh/${bin}`,
      'web', ...patchArgs, '--host', '127.0.0.1', '--port', '0', '--no-open',
    ], {
      env: {
        HOME: root, PATH: '/bin-local:/usr/bin', DSH_HOME: join(root, 'home'),
        DSH_AGENTS_HOME: join(root, 'agents'), XDG_RUNTIME_DIR: root, DSH_TELEMETRY_DISABLED: '1',
      },
      stdio: ['ignore', 'pipe', 'pipe'],
    })
    let output = ''
    for (const stream of [child.stdout, child.stderr]) {
      stream.setEncoding('utf8').on('data', text => { output = (output + text).slice(-8192) })
    }
    await once(child, 'spawn')
    const closed = once(child, 'close')
    try {
      await t.waitFor(() => {
        if (child.exitCode !== null || child.signalCode || output.includes('probe failed:')) return
        assert.ok(output.includes('probe-done') && frames.length >= 8)
      }, { timeout: 25000 })
      assert.ok(/dsh web: http:\/\/127\.0\.0\.1:/.test(output), 'Web readiness')
      assert.ok(output.includes('probe-http: 401'), 'Web rejects unauthenticated loopback GET')
      assert.ok(output.includes('probe-done'), 'SessionStore probe')
      const first = Number(/first-seq: (\d+)/.exec(output)?.[1])
      const blocked = /blocked-seq: (\d+) (\d+)/.exec(output)
      assert.ok(Number.isSafeInteger(first) && blocked, 'Upstream sequence numbers')
      const events = ['start', 'thinking', 'approval_start', 'approval_end', 'completed', 'session_end']
      const expected = events.map((event, i) => ({
        source: 'dsh', session: 'daimao-smoke', event, seq: first + [0, 1, 2, 3, 5, 6][i],
        ...(i < 5 ? { turn: '1' } : {}), ...(i === 2 || i === 3 ? { id: 'a' } : {}),
      }))
      expected.push(...['start', 'error'].map((event, i) => ({
        source: 'dsh', session: 'offline-agent', event, turn: '1', seq: Number(blocked[i + 1]),
      })))
      assert.deepEqual(frames.map(line => JSON.parse(line)), expected)
      await writeFile(join(root, 'stop'), '')
      await t.waitFor(() => assert.notEqual(child.exitCode, null), { timeout: 10000 })
      assert.deepEqual(await closed, [0, null])
    } catch (error) {
      t.diagnostic(output.replace(/https?:\/\/\S+/g, '[URL]'))
      throw error
    } finally {
      if (child.exitCode == null) child.kill('SIGKILL')
      await closed
    }
  })
}

for (const [key, bin] of [
  ['DSH_SOURCE', 'apps/cli/lib/bin.js'],
  ['DSH_CLI_MODULES', '@deepseek-ai/dsh/lib/bin.js'],
]) {
  webTest(key, bin, 'bundle')
  webTest(key, bin, 'install --patch')
}
