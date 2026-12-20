window.__ModuleLoader__.load({
  id: 'dsh-plugin-daimao-ui',
  factory(require) {
    const React = require('react')
    const h = React.createElement
    const encoded = '__DAIMAO_WEBP_BASE64__'
    // Generated at install time from the same pose scheduler as the GTK window.
    const film = '__DAIMAO_TIMELINE__'

    async function decode() {
      let bytes
      if (Uint8Array.fromBase64) bytes = Uint8Array.fromBase64(encoded)
      else {
        const raw = atob(encoded)
        bytes = new Uint8Array(raw.length)
        for (let i = 0; i < raw.length; i++) bytes[i] = raw.charCodeAt(i)
      }
      return createImageBitmap(new Blob([bytes], { type: 'image/webp' }))
    }

    function animate(canvas, sheet) {
      const ctx = canvas.getContext('2d')
      const { width, height } = canvas
      const { columns, offsets, next, still, workCycle, workDelayMs } = film
      const clips = Object.keys(offsets).reverse()
      const reduced = matchMedia('(prefers-reduced-motion: reduce)')
      const step = 1000 / film.fps
      let frame = 0, due, animation
      let goal = 'idle', toolAfter = 0, session, turn
      let workLoops = 0
      const interval = () => 5 + Math.floor(Math.random() * 5)
      let breaths = interval(), unused = [], previous

      function variation() {
        if (!unused.length) unused = [offsets.Listen, offsets.Rub, offsets.Peekaboo, offsets.FoxtailIdle]
        const choices = unused.filter(i => i !== previous)
        previous = choices[Math.floor(Math.random() * choices.length)]
        unused.splice(unused.indexOf(previous), 1)
        breaths = interval()
        return previous
      }

      function paint(i) {
        frame = i
        const clip = clips.find(name => offsets[name] <= i)
        canvas.dataset.clip = clip
        canvas.dataset.frame = i - offsets[clip] + 1
        // Copy replaces all RGBA pixels in one operation, including the holes.
        ctx.globalCompositeOperation = 'copy'
        ctx.drawImage(sheet, (i % columns) * width, Math.floor(i / columns) * height,
          width, height, 0, 0, width, height)
      }

      function tick(now) {
        if (now >= due) {
          let target = goal
          if (target === 'working' && now < toolAfter) {
            if (frame >= offsets.ThinkingIn && frame < offsets.ThinkingOut) target = 'thinking'
            else if (!['WorkIn', 'Working', 'Groove'].includes(canvas.dataset.clip)) target = 'idle'
          }
          let dest = next[target][frame]
          // Count completed laps, even when a request clears before a foot plant.
          if (dest === offsets.Working) {
            workLoops = canvas.dataset.clip === 'WorkIn' ? 0 : (workLoops + 1) % workCycle.length
            dest = workCycle[workLoops]
          }
          // Count only complete Idle wraps. A suspended tab accumulates no debt.
          if (goal === 'idle' && dest === offsets.Idle && canvas.dataset.clip === 'Idle'
            && --breaths === 0) dest = variation()
          paint(dest)
          if (frame === offsets.Done || frame === offsets.Error) goal = 'idle'
          // Preserve clock phase on a 60/120 Hz display. After suspension, only
          // take one step: never skip a blink, a foot plant or a landing.
          due = Math.max(due + step, now + step / 2)
        }
        animation = requestAnimationFrame(tick)
      }

      function set(action, id, currentTurn) {
        // A long idle variation can outlast the status badge. Keep one
        // unplayed result only while the same turn is still selected.
        const sameTurn = session === id && turn === currentTurn
        if (sameTurn && action === 'idle' && !reduced.matches && (goal === 'done' || goal === 'error')) return
        session = id
        turn = currentTurn
        goal = action
        breaths = interval()
        if (goal === 'working') toolAfter = performance.now() + workDelayMs
        if (reduced.matches) paint(still[goal])
      }

      function motion() {
        cancelAnimationFrame(animation)
        workLoops = 0
        breaths = interval()
        if (reduced.matches) return paint(still[canvas.dataset.daimao])
        paint(frame)
        due = performance.now() + step
        animation = requestAnimationFrame(tick)
      }
      reduced.addEventListener('change', motion)
      motion()
      return {
        set,
        dispose() {
          reduced.removeEventListener('change', motion)
          cancelAnimationFrame(animation)
        },
      }
    }

    function Pet({ action = 'idle', id, turn }) {
      const ref = React.useRef(null)
      const player = React.useRef(null)
      const [sheet, setSheet] = React.useState(null)
      React.useEffect(() => {
        let disposed = false
        let bitmap
        decode().then(image => {
          if (disposed) return image.close()
          bitmap = image
          setSheet(image)
        }, () => { /* An omitted or corrupt atlas leaves the shell untouched. */ })
        return () => {
          disposed = true
          bitmap?.close()
        }
      }, [])
      React.useLayoutEffect(() => {
        if (!sheet) return
        player.current = animate(ref.current, sheet)
        return () => {
          player.current.dispose()
          player.current = null
        }
      }, [sheet])
      React.useLayoutEffect(() => player.current?.set(action, id, turn), [sheet, action, id, turn])
      return sheet && h('canvas', {
        ref, width: film.cell[0], height: film.cell[1], 'aria-hidden': true, 'data-daimao': action,
        style: {
          position: 'absolute', right: 10, bottom: 10, display: 'block',
          width: 'clamp(64px, calc(50vw - 510px), 124px)', height: 'auto',
          imageRendering: 'auto', pointerEvents: 'none', userSelect: 'none',
        },
      })
    }

    // The composer only exists for a bound session. Keep its status selectors
    // there, but paint a single canvas in the shell, even on the welcome page.
    const actions = new Map()
    const listeners = new Set()
    function subscribe(notify) {
      listeners.add(notify)
      return () => listeners.delete(notify)
    }
    function ShellPet({ useSessions }) {
      const id = useSessions(s => Object.values(s.byId).find(row => row.retainedBy?.mainView > 0)?.id)
      const state = React.useSyncExternalStore(subscribe, () => actions.get(id))
      return h(Pet, { id, ...state })
    }
    function Overlay(props) {
      return props.useSessions ? h(ShellPet, props) : h(Pet)
    }

    function SessionStatus({ sessionId, useSession, useSessionStatus, useChat }) {
      const running = useSession(s => s.running)
      const waiting = useSessionStatus(table => !!table.get(sessionId)?.pendingInteraction)
      const working = useChat(chat => !!chat.legacy?.runningCalls?.length)
      const turn = useChat(chat => chat.timeline?.turnOrder.at(-1))
      const status = useChat(chat => chat.timeline?.turns.get(turn)?.status)
      const reason = useChat(chat => chat.timeline?.turns.get(turn)?.end?.data?.reason?.kind)
      const active = React.useRef(null)
      const [outcome, setOutcome] = React.useState(null)
      React.useEffect(() => {
        if (status === 'open' && running) active.current = turn
        if (status !== 'closed' || active.current !== turn) {
          setOutcome(null)
          return
        }
        active.current = null
        const result = reason === 'completed' ? 'done'
          : ['error', 'blocked', 'max-tokens'].includes(reason) ? 'error' : null
        setOutcome(result && { turn, result })
        if (result) {
          const timer = setTimeout(() => setOutcome(null), 2500)
          return () => clearTimeout(timer)
        }
      }, [turn, status, reason, status === 'open' && running])
      const result = outcome && outcome.turn === turn && outcome.result
      const action = waiting ? 'waiting' : result || (running ? (working ? 'working' : 'thinking') : 'idle')
      React.useEffect(() => {
        actions.set(sessionId, { action, turn })
        listeners.forEach(notify => notify())
        return () => {
          actions.delete(sessionId)
          listeners.forEach(notify => notify())
        }
      }, [sessionId, action, turn])
      return null
    }

    function Observer(props) {
      return props.useSession && props.useSessionStatus && props.useChat
        ? h(SessionStatus, { ...props, key: props.sessionId })
        : null
    }

    return {
      inject: ['slots'],
      apply(ctx) {
        for (const [name, component] of [['shell.overlay', Overlay], ['conversation.composer.dock', Observer]]) {
          ctx.slots.inject(name, () => ctx.slots.register({ name, id: 'daimao-ui', order: 5 }, component))
        }
      },
    }
  },
})
