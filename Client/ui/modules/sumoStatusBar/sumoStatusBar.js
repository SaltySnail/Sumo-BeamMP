// The bar at the top of the screen with everything Sumo counts down to: next round, game start, time left in the
// round (with the safe zone circle), players without a car yet and the arena clean-up. Short news shows below it.
// This is not a UI app: between rounds players have their own app layout, without the Sumo apps. The Sumo extension
// loads this script and calls window.sumoStatusBar (see callSumoStatusBar in Sumo.lua).
(function () {
  const STATE_MAX_AGE = 5000 // ms, the game clock ticks every second: without updates the player left the server
  const STATUS_MAX_AGE = 2500
  const NEWS_TIME = 4000
  const NEWS_MAX_AGE = 10000
  const MAX_NAMES = 3
  const STAGE_SCREENS = ['arenaVote', 'vehicleSelect'] // these have their own timer

  function formatTime(seconds) {
    const s = Math.max(0, Math.round(Number(seconds) || 0))
    return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0')
  }

  function formatNames(names) {
    if (!Array.isArray(names)) return '' // empty Lua tables can arrive as {}
    const rest = names.length - MAX_NAMES
    return names.slice(0, MAX_NAMES).join(', ') + (rest > 0 ? ' +' + rest : '')
  }

  function onStageScreen(state) {
    return !!state && !state.running && STAGE_SCREENS.includes(state.stage)
  }

  // state: the game state of the client, status: what the server is waiting for. Returns what to show, or null.
  function pickBar(state, stateAt, status, statusAt, now) {
    if (state && state.visible === false) return null
    if (onStageScreen(state)) return null
    if (!status || now - statusAt > STATUS_MAX_AGE) status = null

    if (state && state.running) {
      if (state.time < 0 && status && status.kind === 'waiting') {
        return { label: 'Waiting for', names: formatNames(status.names), value: formatTime(status.timeLeft) }
      }
      if (now - stateAt > STATE_MAX_AGE) return null
      if (state.ending) return { label: 'Arena closes', value: formatTime(state.endtime - state.time - 1) }
      if (state.time < -3) return { label: 'Game starts in', value: formatTime(-state.time) }
      if (state.time < 0) return null // the big 3-2-1
      const left = state.roundLength - state.time
      const bar = { label: 'Round', value: formatTime(left), ring: state.zoneLength > 0 }
      if (left <= 10) bar.urgent = true
      return bar
    }
    if (status && status.kind === 'nextRound') return { label: 'Next round', value: formatTime(status.timeLeft) }
    if (status && status.kind === 'players') {
      return { label: 'Waiting for', value: status.needed + ' more player' + (status.needed === 1 ? '' : 's') }
    }
    return null
  }

  // how far the current safe zone is, 0-1
  function zoneFraction(state, msSinceUpdate) {
    return ((state.zoneElapsed + msSinceUpdate / 1000) % state.zoneLength) / state.zoneLength
  }

  class NewsQueue {
    constructor() { this.items = []; this.shownAt = null }

    push(text, now) {
      if (!text || this.items.some(item => item.text === text)) return
      this.items.push({ text: String(text), at: now })
    }

    current(now, hold) {
      if (this.shownAt !== null && now - this.shownAt >= NEWS_TIME) {
        this.items.shift()
        this.shownAt = null
      }
      if (hold) return null
      if (this.shownAt === null) {
        // items that waited behind another one are still news, only a stage screen can make them too old
        while (this.items.length && now - this.items[0].at > NEWS_MAX_AGE) this.items.shift()
        if (!this.items.length) return null
        this.shownAt = now
      }
      return this.items[0].text
    }
  }

  if (typeof document === 'undefined') { // tests
    module.exports = { pickBar, formatTime, NewsQueue, zoneFraction }
    return
  }

  const root = document.createElement('div')
  root.id = 'sumo-status-bar'
  root.innerHTML = `
    <style>
      #sumo-status-bar { position:fixed; top:46px; left:0; right:0; z-index:0; pointer-events:none; display:flex;
        flex-direction:column; align-items:center; font-family:Roboto, sans-serif; color:#fff; }
      #sumo-status-bar .sb-bar { display:flex; align-items:center; }
      #sumo-status-bar .sb-ring { width:80px; height:80px; border-radius:50%; margin-right:-14px; z-index:1; }
      #sumo-status-bar .sb-ring.sb-pulse { animation:sb-pulse 1s ease-in-out infinite; }
      @keyframes sb-pulse { 0%, 50%, 100% { transform:scale(1); } 25% { transform:scale(1.1); } }
      #sumo-status-bar .sb-box { display:flex; align-items:center; height:48px; padding:0 20px; box-sizing:border-box;
        background:linear-gradient(180deg, rgba(8,10,14,0.92), rgba(8,10,14,0.78)); border-top:3px solid #f5a623; }
      #sumo-status-bar .sb-ring-on .sb-box { padding-left:28px; }
      #sumo-status-bar .sb-label { font-size:14px; letter-spacing:3px; text-transform:uppercase; color:#f5a623; font-weight:700; white-space:nowrap; }
      #sumo-status-bar .sb-names { margin-left:12px; font-size:18px; font-weight:700; max-width:420px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
      #sumo-status-bar .sb-value { margin-left:14px; font-size:28px; font-weight:900; font-variant-numeric:tabular-nums; white-space:nowrap; }
      #sumo-status-bar .sb-urgent .sb-value { color:#ff4d4d; }
      #sumo-status-bar .sb-news { margin-top:8px; padding:7px 16px; font-size:16px; font-weight:500; max-width:700px;
        background:rgba(8,10,14,0.85); text-align:center; }
      #sumo-status-bar [hidden] { display:none; }
    </style>
    <div class="sb-bar" hidden>
      <div class="sb-ring"></div>
      <div class="sb-box"><span class="sb-label"></span><span class="sb-names"></span><span class="sb-value"></span></div>
    </div>
    <div class="sb-news" hidden></div>`
  document.body.insertBefore(root, document.body.firstChild) // first and z-index 0: menus cover it

  const el = name => root.querySelector('.sb-' + name)
  const barEl = el('bar'), ringEl = el('ring'), labelEl = el('label'), namesEl = el('names'), valueEl = el('value'), newsEl = el('news')
  const news = new NewsQueue()
  let state = null, stateAt = 0, status = null, statusAt = 0

  function setText(element, text) {
    if (element.textContent !== text) element.textContent = text
    element.hidden = text === ''
  }

  function render() {
    const now = performance.now()
    const bar = pickBar(state, stateAt, status, statusAt, now)
    barEl.hidden = !bar
    if (bar) {
      setText(labelEl, bar.label)
      setText(namesEl, bar.names || '')
      setText(valueEl, bar.value)
      barEl.classList.toggle('sb-urgent', !!bar.urgent)
      barEl.classList.toggle('sb-ring-on', !!bar.ring)
      ringEl.hidden = !bar.ring
      if (bar.ring) {
        const fraction = zoneFraction(state, now - stateAt)
        const degrees = (fraction * 360).toFixed(1)
        ringEl.style.background = `conic-gradient(${fraction > 0.75 ? 'red' : 'white'} ${degrees}deg, black ${degrees}deg)`
        ringEl.classList.toggle('sb-pulse', (1 - fraction) * state.zoneLength <= 6)
      }
    }
    const hidden = !!state && state.visible === false
    setText(newsEl, news.current(now, hidden || onStageScreen(state)) || '')
  }
  const timer = setInterval(render, 100)

  window.sumoStatusBar = {
    state(data) { state = data; stateAt = performance.now(); render() },
    status(data) { status = data; statusAt = performance.now(); render() },
    news(data) { news.push(data && data.text, performance.now()); render() },
    remove() { clearInterval(timer); root.remove(); delete window.sumoStatusBar }
  }
  const queued = window.sumoStatusBarQueue || [] // calls made while this script was loading
  delete window.sumoStatusBarQueue
  queued.forEach(call => window.sumoStatusBar && window.sumoStatusBar[call[0]](call[1]))
})()
