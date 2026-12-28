// Everything Sumo counts down to, in two places that stay clear of BeamMP's bar (top centre, 40px high):
//  - top right:  one panel with the next round, game start, time left in the round, players without a car yet or the
//                arena clean-up. Short news shows below it. It moves aside while something else is in that corner.
//  - top centre: only the safe zone circle, small because the 3D arrow and its distance float right below it.
// This is not a UI app: between rounds players have their own app layout, without the Sumo apps. The Sumo extension
// loads this script and calls window.sumoStatusBar (see callSumoStatusBar in Sumo.lua).
(function () {
  const STATE_MAX_AGE = 5000 // ms, the game clock ticks every second: without updates the player left the server
  const STATUS_MAX_AGE = 2500
  const NEWS_TIME = 4000
  const NEWS_MAX_AGE = 10000
  const MAX_NAMES = 3
  const MARGIN = 16 // px to the edge of the screen and to whatever else is in the corner
  const TOP = 52 // px, below BeamMP's bar
  const CORNER = [ // what can show at the top right, the panel goes left of it
    '.bindings-app .toggle-icon', '.bindings-app .players-binding', // special vehicle keys, open for 10s after spawning
    '.beammp-player-list-app .plist-container', '.beammp-player-list-app .show-button', // BeamMP's player list, between rounds
    '.bng-app-binding-display .flexible-area', // input hints
    '.sm-root', '.sa-root' // the Sumo menu and admin menu
  ].join(', ')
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
      // until every game has loaded the cars; the clock then skips to the last seconds
      if (state.time < -9) return { label: 'Loading cars', value: 'at most ' + formatTime(-state.time) }
      if (state.time < -3) return { label: 'Game starts in', value: formatTime(-state.time) }
      if (state.time < 0) return null // the big 3-2-1
      const left = state.roundLength - state.time
      const bar = { label: 'Round', value: formatTime(left), pie: state.zoneLength > 0 }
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

  // How far from the right edge the panel has to be to stay clear of the other things in the corner.
  // box: {top, bottom, width} of the panel, others: their rectangles. Never goes past maxRight, the safe zone pie is there.
  function clearRight(box, others, screenWidth, maxRight) {
    let right = MARGIN
    let moved = true
    while (moved && right < maxRight) {
      moved = false
      for (const other of others) {
        if (other.right <= other.left || other.bottom <= other.top) continue // hidden
        const boxRight = screenWidth - right
        if (other.bottom <= box.top || other.top >= box.bottom || other.right <= boxRight - box.width || other.left >= boxRight + MARGIN / 2) continue
        const needed = screenWidth - other.left + MARGIN / 2
        if (needed > right) { right = needed; moved = true }
      }
    }
    return Math.min(right, Math.max(MARGIN, maxRight))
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
    module.exports = { pickBar, formatTime, NewsQueue, zoneFraction, clearRight }
    return
  }

  if (window.sumoStatusBar) window.sumoStatusBar.remove() // an older version
  const root = document.createElement('div')
  root.id = 'sumo-status-bar'
  root.innerHTML = `
    <style>
      #sumo-status-bar { position:fixed; top:0; left:0; right:0; bottom:0; z-index:0; pointer-events:none;
        font-family:Roboto, sans-serif; color:#fff; }
      #sumo-status-bar [hidden] { display:none !important; }

      #sumo-status-bar .sb-corner { position:absolute; top:${TOP}px; right:${MARGIN}px; display:flex; flex-direction:column; align-items:flex-end; text-align:right; transition:right 0.2s, top 0.2s; }
      #sumo-status-bar .sb-panel { min-width:132px; max-width:300px; box-sizing:border-box; padding:8px 13px 8px 16px;
        background:rgba(8,10,14,0.68); border-right:3px solid #f5a623; border-radius:4px; }
      #sumo-status-bar .sb-label { font-size:12px; line-height:16px; letter-spacing:1.5px; text-transform:uppercase; color:rgba(255,255,255,0.7); font-weight:500; white-space:nowrap; }
      #sumo-status-bar .sb-value { font-size:28px; line-height:32px; font-weight:700; font-variant-numeric:tabular-nums; white-space:nowrap; }
      #sumo-status-bar .sb-value.sb-words { font-size:18px; line-height:26px; }
      #sumo-status-bar .sb-names { font-size:14px; line-height:20px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
      #sumo-status-bar .sb-urgent { border-right-color:#ff4d4d; }
      #sumo-status-bar .sb-urgent .sb-value { color:#ff4d4d; }
      #sumo-status-bar .sb-news { margin-top:6px; max-width:300px; box-sizing:border-box; padding:6px 12px; font-size:14px; line-height:20px;
        background:rgba(8,10,14,0.68); border-radius:4px; }

      #sumo-status-bar .sb-pie { --size:clamp(50px, 6vh, 72px); position:absolute; top:48px; left:50%; width:var(--size); height:var(--size);
        margin-left:calc(var(--size) / -2); border-radius:50%; }
      #sumo-status-bar .sb-pie.sb-pulse { animation:sb-pulse 1s ease-in-out infinite; }
      @keyframes sb-pulse { 0%, 50%, 100% { transform:scale(1); } 25% { transform:scale(1.08); } }
    </style>
    <div class="sb-corner">
      <div class="sb-panel" hidden><div class="sb-label"></div><div class="sb-value"></div><div class="sb-names"></div></div>
      <div class="sb-news" hidden></div>
    </div>
    <div class="sb-pie" hidden></div>`
  document.body.insertBefore(root, document.body.firstChild) // first and z-index 0: menus cover it

  const el = name => root.querySelector('.sb-' + name)
  const cornerEl = el('corner'), panelEl = el('panel'), pieEl = el('pie'), labelEl = el('label'), namesEl = el('names'), valueEl = el('value'), newsEl = el('news')
  const news = new NewsQueue()
  let state = null, stateAt = 0, status = null, statusAt = 0

  function setText(element, text) {
    if (element.textContent !== text) element.textContent = text
    element.hidden = text === ''
  }

  function render() {
    const now = performance.now()
    const bar = pickBar(state, stateAt, status, statusAt, now)
    panelEl.hidden = !bar
    if (bar) {
      setText(labelEl, bar.label)
      setText(namesEl, bar.names || '')
      setText(valueEl, bar.value)
      valueEl.classList.toggle('sb-words', !/^[\d:]+$/.test(bar.value))
      panelEl.classList.toggle('sb-urgent', !!bar.urgent)
    }
    pieEl.hidden = !bar || !bar.pie
    if (!pieEl.hidden) { // fills up until the safe zone closes
      const fraction = zoneFraction(state, now - stateAt)
      const degrees = (fraction * 360).toFixed(1)
      pieEl.style.background = `conic-gradient(${fraction > 0.75 ? 'red' : 'white'} ${degrees}deg, black ${degrees}deg)`
      pieEl.classList.toggle('sb-pulse', (1 - fraction) * state.zoneLength <= 6)
    }
    const hidden = !!state && state.visible === false
    setText(newsEl, news.current(now, hidden || onStageScreen(state)) || '')
    if (panelEl.hidden && newsEl.hidden) return
    const rects = selector => Array.from(document.querySelectorAll(selector), other => other.getBoundingClientRect())
    const { width, height } = cornerEl.getBoundingClientRect()
    const top = Math.max(TOP, ...rects('.toast-item').map(toast => toast.bottom + MARGIN / 2)) // below pop-ups, also our own (sumoNotify)
    const half = window.innerWidth / 2 - 50 // the safe zone pie and the arrow are in the middle
    const right = clearRight({ top, bottom: top + height, width }, rects(CORNER), window.innerWidth, half - panelEl.offsetWidth)
    cornerEl.style.top = top + 'px'
    cornerEl.style.right = right + 'px'
    newsEl.style.maxWidth = Math.min(300, half - right) + 'px'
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
