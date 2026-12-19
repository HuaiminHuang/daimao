import { lstat } from 'node:fs/promises'
import { createConnection } from 'node:net'
import { isAbsolute, join } from 'node:path'

export const name = 'daimao-observer'
export const inject = ['sessions']

function validId(value) {
  return typeof value === 'string' && value.length > 0 && value.length <= 512 &&
    value.isWellFormed() && [...value].length <= 256
}

function ordinal(value) {
  return Number.isSafeInteger(value) && value >= 0
}

function pair(pending, id, startKind) {
  if (!validId(id)) return
  if (startKind) {
    if (pending.has(id)) return
    pending.set(id, startKind)
    return `${startKind}_start`
  }
  const kind = pending.get(id)
  if (pending.delete(id)) return `${kind}_end`
}

function outcome(kind) {
  switch (kind) {
    case 'completed': return 'completed'
    case 'aborted': return 'interrupted'
    case 'blocked':
    case 'max-tokens':
    case 'error': return 'error'
    default: return 'unknown'
  }
}

async function deliver(dir, uid, line) {
  const path = join(dir, 'events.sock')
  // Linux sockaddr_un.sun_path includes the terminating NUL.
  if (Buffer.byteLength(path) > 107) return
  const parent = await lstat(dir)
  if (!parent.isDirectory() || parent.uid !== uid || (parent.mode & 0o777) !== 0o700) return
  const target = await lstat(path)
  if (!target.isSocket() || target.uid !== uid || (target.mode & 0o777) !== 0o600) return
  await new Promise(resolve => {
    const socket = createConnection({ path })
    socket.unref()
    socket.once('close', resolve)
    socket.once('error', () => socket.destroy())
    socket.setTimeout(150, () => socket.destroy())
    socket.once('connect', () => socket.end(line, () => socket.destroy()))
  })
}

function sender() {
  const uid = process.getuid()
  const runtime = process.env.XDG_RUNTIME_DIR
  const dir = runtime && isAbsolute(runtime) ? join(runtime, 'daimao') : `/tmp/daimao-${uid}`
  // Serialize connections across sessions; never retain the original event or wait in Cordis.
  let tail = Promise.resolve()
  let pending = 0
  return frame => {
    if (pending >= 256) return
    const line = JSON.stringify({ source: 'dsh', ...frame }) + '\n'
    if (Buffer.byteLength(line) > 4096) return
    pending++
    tail = tail.then(() => deliver(dir, uid, line)).catch(() => {}).finally(() => { pending-- })
  }
}

export function apply(ctx) {
  if (process.platform !== 'linux') return
  const send = sender()
  const states = new WeakMap()

  ctx.on('session/event', (session, event) => {
    const { id, header } = session
    if (header?.origin === 'subagent' || header?.delegationDepth > 0 || !validId(id)) return
    const { type, seq, data } = event
    const state = states.get(session) ?? { seq: -1, turn: null }
    if (!ordinal(seq) || seq <= state.seq) return
    state.seq = seq
    states.set(session, state)

    if (type === 'turn/start' && ordinal(data?.turn)) {
      state.turn = { number: data.turn, tools: new Map(), approvals: new Map() }
    }
    const turn = state.turn
    if (!turn) return
    const frame = { session: id, seq, turn: String(turn.number) }
    if (type === 'approval/asked' || type === 'approval/decided') {
      const event = pair(turn.approvals, data?.id, type === 'approval/asked' && 'approval')
      if (event) send({ ...frame, event, id: data.id })
      return
    }
    if (data?.turn !== turn.number) return
    switch (type) {
      case 'turn/start':
        send({ ...frame, event: 'start' })
        break
      case 'step/start':
      case 'llm/retry':
      case 'llm/retry-started':
      case 'compaction/start':
        send({ ...frame, event: 'thinking' })
        break
      case 'tool/call':
      case 'tool/result': {
        // Only the classification crosses the socket. Never inspect arguments or answers.
        const start = type === 'tool/call'
        const id = start ? data.callId : data.message?.toolCallId
        const event = pair(turn.tools, id, start && (data.name === 'ask_user_question' ? 'question' : 'tool'))
        if (event) send({ ...frame, event, id })
        break
      }
      case 'turn/end':
        state.turn = null
        send({ ...frame, event: outcome(data.reason?.kind) })
    }
  })

  ctx.on('session/disposed', session => {
    const state = states.get(session)
    if (!state) return
    states.delete(session)
    // Disposal is a lifecycle callback outside the append log.
    if (ordinal(state.seq + 1)) send({ session: session.id, seq: state.seq + 1, event: 'session_end' })
  })
}
