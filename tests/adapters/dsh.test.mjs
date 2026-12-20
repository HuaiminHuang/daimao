import test from 'node:test'
import assert from 'node:assert/strict'
import { execFile } from 'node:child_process'
import { EventEmitter, once } from 'node:events'
import { chmod, mkdir, mkdtemp, readFile, rm } from 'node:fs/promises'
import { createServer } from 'node:net'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { promisify } from 'node:util'
import * as plugin from '../../adapters/dsh/index.js'

async function fixture(t) {
  assert.equal(typeof plugin?.apply, 'function', 'Cordis apply export')
  const old = process.env.XDG_RUNTIME_DIR
  const root = await mkdtemp(join(tmpdir(), 'dm-'))
  process.env.XDG_RUNTIME_DIR = root
  const dir = join(root, 'daimao')
  const path = join(dir, 'events.sock')
  const lines = []
  const server = createServer(socket => {
    let line = ''
    socket.setEncoding('utf8')
    socket.on('data', chunk => { line += chunk })
    socket.on('end', () => lines.push(line))
  })
  t.after(async () => {
    if (old === undefined) delete process.env.XDG_RUNTIME_DIR
    else process.env.XDG_RUNTIME_DIR = old
    if (server.listening) await new Promise(resolve => server.close(resolve))
    await rm(root, { recursive: true, force: true })
  })
  await mkdir(dir, { mode: 0o700 })
  server.listen(path)
  await once(server, 'listening')
  await chmod(path, 0o600)
  const ctx = new EventEmitter()
  plugin.apply(ctx)
  const emit = (session, seq, type, data) => {
    for (const listener of ctx.listeners('session/event')) {
      assert.equal(listener(session, { seq, type, data }), undefined)
    }
  }
  async function read(count) {
    await t.waitFor(() => assert.ok(lines.length >= count), { timeout: 3000 })
    return lines.map(line => {
      assert.match(line, /^[^\n]+\n$/)
      assert.ok(Buffer.byteLength(line) <= 4096)
      return JSON.parse(line)
    })
  }
  return { ctx, emit, read, path, dir, server }
}

function frame(session, seq, event, turn, id) {
  return { source: 'dsh', session, seq, event, ...(turn == null ? {} : { turn: String(turn) }), ...(id ? { id } : {}) }
}

test('parallel tools, approvals and retries preserve wire order and redact payloads', async t => {
  const { ctx, emit, read } = await fixture(t)
  const s = { id: 's', header: { parentSession: 'fork-source' } }
  const send = (seq, type, data) => emit(s, seq, type, { ...data, secret: 'private' })
  send(0, 'turn/start', { turn: 1 })
  send(1, 'step/start', { turn: 1 })
  send(2, 'tool/call', { turn: 1, callId: 'a', arguments: 'private' })
  send(3, 'tool/call', { turn: 1, callId: 'b' })
  send(4, 'approval/asked', { id: 'p' })
  send(5, 'approval/asked', { id: 'q' })
  send(6, 'approval/decided', { id: 'q' })
  send(6, 'approval/decided', { id: 'q' })
  send(7, 'tool/result', { turn: 1, message: { toolCallId: 'b', isError: true, content: 'private' } })
  send(8, 'approval/decided', { id: 'p' })
  send(9, 'tool/result', { turn: 1, message: { toolCallId: 'a' } })
  send(10, 'llm/retry', { turn: 1, retryId: 'private', failure: 'private' })
  send(11, 'llm/retry-started', { turn: 1 })
  send(12, 'compaction/start', { turn: 1 })
  send(13, 'turn/end', { turn: 1, reason: { kind: 'completed' } })
  ctx.emit('session/disposed', s)
  ctx.emit('session/disposed', s)
  assert.deepEqual(await read(15), [
    ['start'], ['thinking'], ['tool_start', 'a'], ['tool_start', 'b'],
    ['approval_start', 'p'], ['approval_start', 'q'], ['approval_end', 'q'],
    ['tool_end', 'b'], ['approval_end', 'p'], ['tool_end', 'a'],
    ['thinking'], ['thinking'], ['thinking'], ['completed'], ['session_end'],
  ].map(([event, id], seq) => frame('s', seq, event, seq === 14 ? null : 1, id)))
})

test('isolates sessions, rejects stale, child, malformed and out-of-turn events', async t => {
  const { ctx, emit, read } = await fixture(t)
  const a = { id: 'a' }, b = { id: 'b' }
  for (const s of [{ id: '' }, { id: 'x'.repeat(257) }, { id: 'child', header: { origin: 'subagent' } },
    { id: 'nested', header: { delegationDepth: 2 } }]) {
    emit(s, 0, 'turn/start', { turn: 1 })
    ctx.emit('session/disposed', s)
  }
  for (const seq of [-1, 0.5, NaN, 2 ** 53]) emit(a, seq, 'turn/start', { turn: 1 })
  emit(a, 1, 'approval/asked', { id: 'old' })
  emit(a, 4, 'turn/start', { turn: 3 })
  emit(b, 0, 'turn/start', { turn: 0 })
  emit(a, 3, 'turn/start', { turn: 2 })
  emit(a, 5, 'tool/call', { turn: 3, callId: 'x'.repeat(257) })
  emit(a, 6, 'tool/result', { turn: 3 })
  emit(a, 7, 'turn/end', { turn: 2, reason: { kind: 'completed' } })
  emit(a, 8, 'approval/asked', { id: 'p' })
  emit(b, 1, 'approval/asked', { id: 'p' })
  ctx.emit('session/disposed', a)
  emit(b, 2, 'turn/end', { turn: 0, reason: { kind: 'aborted' } })
  emit(b, 3, 'approval/decided', { id: 'p' })
  emit({ id: 'a' }, 0, 'turn/start', { turn: 1 })
  assert.deepEqual(await read(7), [
    frame('a', 4, 'start', 3), frame('b', 0, 'start', 0),
    frame('a', 8, 'approval_start', 3, 'p'), frame('b', 1, 'approval_start', 0, 'p'),
    frame('a', 9, 'session_end'), frame('b', 2, 'interrupted', 0), frame('a', 0, 'start', 1),
  ])
})

test('unmatched and duplicate end events cannot clear other work or cross turns', async t => {
  const { emit, read } = await fixture(t)
  const s = { id: 's' }
  emit(s, 0, 'turn/start', { turn: 1 })
  emit(s, 1, 'approval/asked', { id: 'p' })
  emit(s, 2, 'tool/call', { turn: 1, callId: 'p' })
  emit(s, 3, 'tool/result', { turn: 1, message: { toolCallId: 'p' } })
  emit(s, 4, 'tool/result', { turn: 1, message: { toolCallId: 'p' } })
  emit(s, 5, 'turn/end', { turn: 1, reason: { kind: 'aborted' } })
  emit(s, 6, 'turn/start', { turn: 2 })
  emit(s, 7, 'approval/decided', { id: 'p' })
  emit(s, 8, 'turn/end', { turn: 2, reason: { kind: 'completed' } })
  assert.deepEqual(await read(7), [
    frame('s', 0, 'start', 1), frame('s', 1, 'approval_start', 1, 'p'),
    frame('s', 2, 'tool_start', 1, 'p'), frame('s', 3, 'tool_end', 1, 'p'),
    frame('s', 5, 'interrupted', 1), frame('s', 6, 'start', 2), frame('s', 8, 'completed', 2),
  ])
})

test('user questions wait for their own result without forwarding the prompt or answer', async t => {
  const { emit, read } = await fixture(t)
  const session = { id: 's' }
  const send = (seq, type, data) => emit(session, seq, type, { turn: 1, ...data })
  send(0, 'turn/start')
  send(1, 'tool/call', { callId: 'one', name: 'ask_user_question', arguments: 'private question' })
  send(2, 'tool/call', { callId: 'one', name: 'other' })
  send(3, 'tool/call', { callId: 'two', name: 'ask_user_question_extra' })
  send(4, 'approval/asked', { id: 'one' })
  send(5, 'tool/result', { message: { toolCallId: 'one', content: 'private answer' } })
  send(6, 'tool/result', { message: { toolCallId: 'one' } })
  send(7, 'approval/decided', { id: 'one' })
  send(8, 'tool/result', { message: { toolCallId: 'two' } })
  send(9, 'turn/end', { reason: { kind: 'completed' } })
  assert.deepEqual(await read(8), [
    frame('s', 0, 'start', 1),
    frame('s', 1, 'question_start', 1, 'one'),
    frame('s', 3, 'tool_start', 1, 'two'),
    frame('s', 4, 'approval_start', 1, 'one'),
    frame('s', 5, 'question_end', 1, 'one'),
    frame('s', 7, 'approval_end', 1, 'one'),
    frame('s', 8, 'tool_end', 1, 'two'),
    frame('s', 9, 'completed', 1),
  ])
})

test('only explicit completion succeeds, failures and uncertain outcomes stay distinct', async t => {
  const { emit, read } = await fixture(t)
  const s = { id: 's' }
  const expected = []
  for (const [turn, kind] of ['error', 'blocked', 'max-tokens', 'interrupted', 'forked', 'future'].entries()) {
    emit(s, turn * 2, 'turn/start', { turn })
    emit(s, turn * 2 + 1, 'turn/end', { turn, reason: { kind, error: 'private' } })
    expected.push(frame('s', turn * 2, 'start', turn),
      frame('s', turn * 2 + 1, turn < 3 ? 'error' : 'unknown', turn))
  }
  assert.deepEqual(await read(expected.length), expected)
})

test('unsafe permissions and absent receiver stay silent and do not keep DSH alive', async t => {
  const { path, dir, server } = await fixture(t)
  let connections = 0
  server.on('connection', () => { connections++ })
  const url = new URL('../../adapters/dsh/index.js', import.meta.url)
  const script = `
    import { EventEmitter } from 'node:events'
    import { apply } from ${JSON.stringify(url.href)}
    const ctx = new EventEmitter()
    apply(ctx)
    ctx.emit('session/event', { id: 'offline' }, { type: 'turn/start', seq: 0, data: { turn: 1 } })
  `
  async function probe() {
    const { stdout, stderr } = await promisify(execFile)(process.execPath,
      ['--input-type=module', '-e', script], { timeout: 3000 })
    assert.equal(stdout + stderr, '')
    assert.equal(connections, 0)
  }
  await chmod(path, 0o666)
  await probe()
  await chmod(path, 0o600)
  await chmod(dir, 0o755)
  await probe()
  await chmod(dir, 0o700)
  await new Promise(resolve => server.close(resolve))
  await probe()
})

const official = { skip: !process.env.DSH_SOURCE }
const load = file => import(pathToFileURL(join(process.env.DSH_SOURCE, file, 'lib/index.js')))

test('optional official Cordis + scoped SessionStore lifecycle', official, async t => {
  const { read } = await fixture(t)
  const { Context } = await load('vendor/cordis')
  const { SessionStore } = await load('packages/core/session')
  const { createScope } = await load('packages/core/scope')
  const ctx = new Context()
  t.after(() => ctx.fiber.dispose())
  await ctx.plugin(SessionStore)
  await ctx.plugin(plugin)
  let owner
  await ctx.plugin({ inject: ['sessions'], apply(inner) { owner = createScope(inner, {}) } })
  const unrelated = createScope(ctx, {})
  t.after(async () => { await owner.dispose(); await unrelated.dispose() })
  let leaked = false
  unrelated.ctx.on('session/event', () => { leaked = true })
  const sessions = owner.ctx.sessions
  const session = sessions.prepare('official')
  const detach = sessions.enter(session)
  sessions.announce(session)
  session.append('turn/start', { turn: 1 })
  session.append('turn/end', { turn: 1, reason: { kind: 'completed' } })
  detach()
  assert.equal(leaked, false)
  assert.deepEqual(await read(3), [frame('official', 0, 'start', 1),
    frame('official', 1, 'completed', 1), frame('official', 2, 'session_end')])
})

test('optional official Web bundle composition and real AgentLoop without a provider', official, async t => {
  const { read } = await fixture(t)
  const { bundlePatchPaths, composeEntries, loadOverlayPatches } = await load('packages/boot/app-boot')
  const dirs = ['base', 'web-app'].map(name => join(process.env.DSH_SOURCE, 'packages/bundle', name))
  dirs.push(fileURLToPath(new URL('../../adapters/dsh/', import.meta.url)))
  const layers = await Promise.all(dirs.map(async dir => {
    const manifest = JSON.parse(await readFile(join(dir, 'package.json'), 'utf8'))
    return bundlePatchPaths(dir, manifest.dsh.bundle).flatMap(file => loadOverlayPatches('dsh', file))
  }))
  const rows = composeEntries(layers)
  assert.deepEqual(rows.filter(row => row.id === 'daimao-observer').map(row => row.name), ['dsh-plugin-daimao'])
  assert.ok(rows.some(row => row.id === 'session' && !row.disabled))
  const { Context } = await load('vendor/cordis')
  const { mountAgentLoopTestDependencies, mountAgentLoopTestHarness } = await load('packages/test-support/agent-loop-testkit')
  const { createUserMessage } = await load('packages/llm/llm')
  const ctx = new Context()
  t.after(() => ctx.fiber.dispose())
  await mountAgentLoopTestDependencies(ctx)
  await ctx.plugin(plugin)
  const harness = await mountAgentLoopTestHarness(ctx)
  ctx.on('agent/pre-step', async () => ({ kind: 'reject' }))
  const agent = await harness.create('offline', { provider: 'offline', model: 'offline' })
  agent.followup(createUserMessage({ content: [{ type: 'text', text: 'private' }], source: { kind: 'user' } }))
  await agent.whenIdle()
  const turns = agent.session.snapshotEvents().filter(event => event.type.startsWith('turn/'))
  assert.deepEqual(turns.map(event => event.type), ['turn/start', 'turn/end'])
  assert.equal(turns[1].data.reason.kind, 'blocked')
  assert.deepEqual(await read(2), [
    frame('offline', turns[0].seq, 'start', 1), frame('offline', turns[1].seq, 'error', 1),
  ])
})
