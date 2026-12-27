// The boost of the player's car as a flame at the bottom centre: it grows and gets hotter in stages while it charges,
// glows when it can fire and flares up when it does. Boosts with more charges have a flame for each.
// Not a UI app, because between rounds players have their own app layout. SumoBoostBar.lua loads this script and calls
// window.sumoBoostBar.show with the state from SumoBoostState.lua, null hides it. Tests: tests/boostBar_test.js
(function () {
  const BOTTOM = 10 // px
  const FLAME_HEIGHT = 84 // px
  const FOOT_HEIGHT = 34 // px, the stages and the label
  const FLARE = 1.25 // how much a flame grows when it fires
  const REACH = BOTTOM + FOOT_HEIGHT + FLAME_HEIGHT * FLARE // px from the bottom of the screen, the reset prompt starts at 190
  const STAGES = 4
  const COVER_INTERVAL = 200 // ms
  const COVERS = '.srp-box, .ss-spectator, .ss-screen' // the reset prompt, the spectator panel and the votes

  const LABELS = {
    btn_a: 'A', btn_b: 'B', btn_x: 'X', btn_y: 'Y', btn_l: 'LB', btn_r: 'RB', btn_start: 'Start', btn_back: 'Back',
    btn_lt: 'Left stick', btn_rt: 'Right stick', triggerl: 'LT', triggerr: 'RT',
    upov: 'D-pad up', dpov: 'D-pad down', lpov: 'D-pad left', rpov: 'D-pad right'
  }
  const CHARGE_NAMES = { 2: 'Double charge', 3: 'Triple charge' }

  function keyLabel(control, keyboard) {
    if (!control) return ''
    const numbered = /^button(\d+)$/.exec(control)
    if (numbered) return 'Button ' + numbered[1]
    if (LABELS[control]) return LABELS[control]
    const text = String(control).replace(/_/g, ' ')
    return keyboard ? text.toUpperCase() : text.charAt(0).toUpperCase() + text.slice(1)
  }

  function nameOf(state) {
    if (state.status === 'critical') return 'Let go!'
    if (state.status === 'broken') return 'Blown up'
    if (state.kind !== 'tank') return { overheat: 'Overheat', nitrous: 'Nitrous' }[state.kind] || ''
    if (state.charges > 1) return CHARGE_NAMES[state.charges] || state.charges + ' charges'
    return state.charges === 1 ? 'One shot' : 'Burn'
  }

  const clamp = value => Math.min(Math.max(Number(value) || 0, 0), 1)

  // Where the stages of a single flame end. The first one of a burn is what it takes to fire, the last one of an
  // overheat is the red zone.
  function stageEnds(state) {
    const first = state.mark || (state.danger || 1) / (state.danger ? STAGES - 1 : STAGES)
    const lastEven = state.danger || 1
    const count = state.danger ? STAGES - 1 : STAGES
    const ends = []
    for (let i = 0; i < count; i++) ends.push(first + (lastEven - first) * i / (count - 1))
    if (state.danger) ends.push(1)
    return ends
  }

  function moodOf(state, i, next, burning) {
    const full = state.cells[i] >= 1
    switch (state.status) {
      case 'boosting': return i === burning ? 'fire' : full ? 'ready' : 'idle'
      case 'critical': return 'critical'
      case 'cooldown': return 'cold'
      case 'broken': return 'broken'
      case 'armed': return 'ready'
      case 'ready': if (full || state.cells.length === 1) return 'ready'
    }
    return state.charging && i === next ? 'charging' : 'idle'
  }

  // What to draw for a state of SumoBoostState.lua, null for nothing
  function describe(state) {
    if (!state || !Array.isArray(state.cells) || !state.cells.length) return null
    const levels = state.cells.map(clamp)
    const ends = levels.length > 1 ? [0.25, 0.5, 0.75, 1] : stageEnds(state)
    const next = levels.findIndex(level => level < 1) // the one that charges, or burns
    const burning = next < 0 ? levels.length - 1 : next
    const usable = ['ready', 'off', 'armed'].includes(state.status)
    return {
      kind: state.kind,
      name: nameOf(state),
      key: usable ? keyLabel(state.key, state.keyboard) : '',
      flames: levels.map((level, i) => ({
        level,
        stage: ends.filter(end => level >= end - 0.001).length,
        mood: moodOf(state, i, next, burning),
        sparks: !!state.charging && i === next
      })),
      stages: levels.length > 1 ? [] : ends.map((end, i) => {
        const start = i ? ends[i - 1] : 0
        return { level: clamp((levels[0] - start) / (end - start)), danger: !!state.danger && i === ends.length - 1 }
      })
    }
  }

  function isCovered(box, others) {
    return others.some(other => other.right > other.left && other.bottom > other.top &&
      other.right > box.left && other.left < box.right && other.bottom > box.top && other.top < box.bottom)
  }

  if (typeof document === 'undefined') { // tests
    module.exports = { describe, keyLabel, isCovered, REACH }
    return
  }

  const OUTER = 'M33 2C36 17 57 28 57 53C57 69 46 79 32 79C18 79 7 69 7 53C7 42 13 35 18 27C20 33 22 36 25 37C24 24 26 12 33 2Z'
  const MIDDLE = 'M34 25C35 36 48 42 48 58C48 70 41 78 32 78C23 78 16 70 16 59C16 51 21 47 24 41C26 45 27 47 29 48C29 39 30 32 34 25Z'
  const CORE = 'M33 47C34 54 41 57 41 66C41 73 37 78 32 78C27 78 23 73 23 67C23 60 30 56 33 47Z'
  const FLAME = `
    <div class="bb-glow"></div>
    <svg viewBox="0 0 64 80"><path class="bb-shape" d="${OUTER}"/>
      <g class="bb-body"><path class="bb-outer" d="${OUTER}"/><path class="bb-middle" d="${MIDDLE}"/><path class="bb-core" d="${CORE}"/></g>
      <path class="bb-rim" d="${OUTER}"/></svg>
    <div class="bb-sparks"><i></i><i></i><i></i><i></i></div>
    <div class="bb-wave"></div>`

  if (window.sumoBoostBar) window.sumoBoostBar.remove() // an older version
  const root = document.createElement('div')
  root.id = 'sumo-boost-bar'
  root.innerHTML = `
    <style>
      #sumo-boost-bar { display:none; position:absolute; left:0; right:0; bottom:${BOTTOM}px; justify-content:center;
        pointer-events:none; user-select:none; font-family:Roboto, sans-serif; color:#fff; transition:opacity 0.15s; }
      .ui-apps-overlay ~ #sumo-boost-bar.bb-open { display:flex; } /* the game removes .ui-apps-overlay to hide the apps */
      #sumo-boost-bar.bb-covered { opacity:0; }
      #sumo-boost-bar .bb-box { position:relative; display:flex; flex-direction:column; align-items:center; }
      #sumo-boost-bar .bb-box::before { content:''; position:absolute; inset:-6px -34px -10px; /* keeps it readable on snow and sky */
        background:radial-gradient(closest-side, rgba(6,8,12,0.5), rgba(6,8,12,0.28) 60%, transparent); }
      #sumo-boost-bar .bb-flames { position:relative; display:flex; align-items:flex-end; height:${FLAME_HEIGHT}px; }

      #sumo-boost-bar .bb-flame { --out:#a92c14; --mid:#d9541c; --in:#ff8a3a; position:relative; height:100%; aspect-ratio:0.8; transform-origin:50% 100%;
        transition:transform 0.12s ease-out; }
      #sumo-boost-bar .bb-flame.bb-s1 { --out:#d63a12; --mid:#ff6a1a; --in:#ffa84a; }
      #sumo-boost-bar .bb-flame.bb-s2 { --out:#f0500f; --mid:#ff8a1f; --in:#ffd066; }
      #sumo-boost-bar .bb-flame.bb-s3 { --out:#ff6a0d; --mid:#ffab2b; --in:#ffe89a; }
      #sumo-boost-bar .bb-flame.bb-s4 { --out:#ff7a12; --mid:#ffc93c; --in:#ffffff; }
      #sumo-boost-bar .bb-flame.bb-fire { --out:#ff7a12; --mid:#ffb52e; --in:#fff3cf; }
      #sumo-boost-bar .bb-nitrous .bb-flame { --out:#1f5cff; --mid:#4fa8ff; --in:#e6f7ff; }
      #sumo-boost-bar .bb-flame.bb-cold { --out:#40566e; --mid:#6f8ba6; --in:#a9c4da; }
      #sumo-boost-bar .bb-flame.bb-critical { --out:#ff1f1f; --mid:#ff5a3c; --in:#ffffff; }
      #sumo-boost-bar .bb-flame.bb-broken { --out:#2a2a2d; --mid:#3b3b3f; --in:#55555a; }

      #sumo-boost-bar .bb-flame svg { position:absolute; inset:0; width:100%; height:100%; overflow:visible; }
      #sumo-boost-bar .bb-shape { fill:rgba(8,10,14,0.62); }
      #sumo-boost-bar .bb-rim { fill:none; stroke:rgba(255,255,255,0.4); stroke-width:1.6; }
      #sumo-boost-bar .bb-ready .bb-rim, #sumo-boost-bar .bb-critical .bb-rim { stroke:var(--mid); stroke-width:2.4; }
      #sumo-boost-bar .bb-fire .bb-rim { stroke:none; }
      #sumo-boost-bar .bb-fire .bb-shape { fill:rgba(255,90,10,0.25); }
      #sumo-boost-bar .bb-nitrous .bb-fire .bb-shape { fill:rgba(40,110,255,0.25); }
      #sumo-boost-bar .bb-body, #sumo-boost-bar .bb-outer, #sumo-boost-bar .bb-middle, #sumo-boost-bar .bb-core { transform-origin:32px 79px; }
      #sumo-boost-bar g.bb-body { transition:transform 0.09s linear; }
      #sumo-boost-bar .bb-outer { fill:var(--out); }
      #sumo-boost-bar .bb-middle { fill:var(--mid); }
      #sumo-boost-bar .bb-core { fill:var(--in); }
      #sumo-boost-bar .bb-idle g.bb-body { opacity:0.75; }

      #sumo-boost-bar .bb-glow { position:absolute; inset:-28% -45% -12%; opacity:0; background:radial-gradient(closest-side, var(--mid), transparent); }
      #sumo-boost-bar .bb-charging .bb-glow { opacity:0.2; }
      #sumo-boost-bar .bb-ready .bb-glow { animation:bb-pulse 0.9s ease-in-out infinite alternate; }
      #sumo-boost-bar .bb-fire .bb-glow { opacity:0.95; animation:bb-flash 0.12s linear infinite alternate; }
      #sumo-boost-bar .bb-critical .bb-glow { animation:bb-alarm 0.14s linear infinite alternate; }

      #sumo-boost-bar .bb-charging path, #sumo-boost-bar .bb-ready path { animation:bb-flicker 0.7s ease-in-out infinite alternate; }
      #sumo-boost-bar .bb-fire path, #sumo-boost-bar .bb-critical path { animation:bb-flicker 0.13s linear infinite alternate; }
      #sumo-boost-bar .bb-flame .bb-middle { animation-duration:0.5s; animation-direction:alternate-reverse; }
      #sumo-boost-bar .bb-flame .bb-core { animation-duration:0.37s; }
      #sumo-boost-bar .bb-fire .bb-middle, #sumo-boost-bar .bb-critical .bb-middle { animation-duration:0.1s; }
      #sumo-boost-bar .bb-fire .bb-core, #sumo-boost-bar .bb-critical .bb-core { animation-duration:0.08s; }
      #sumo-boost-bar .bb-flame .bb-shape, #sumo-boost-bar .bb-flame .bb-rim { animation:none; }
      #sumo-boost-bar .bb-fire { transform:scale(1.12, ${FLARE}); }
      #sumo-boost-bar .bb-flame.bb-critical { animation:bb-shake 0.1s linear infinite; }

      #sumo-boost-bar .bb-wave { position:absolute; left:50%; bottom:8%; width:70px; height:70px; margin:0 0 -20px -35px; box-sizing:border-box; border:4px solid var(--in); border-radius:50%; opacity:0; }
      #sumo-boost-bar .bb-fire .bb-wave { animation:bb-wave 0.45s ease-out; } /* once, when it fires */

      #sumo-boost-bar .bb-sparks { display:none; position:absolute; inset:0; }
      #sumo-boost-bar .bb-spark .bb-sparks { display:block; }
      #sumo-boost-bar .bb-sparks i { position:absolute; bottom:4%; left:18%; width:4px; height:4px; border-radius:50%; background:#ffd98a; opacity:0; animation:bb-rise 0.8s linear infinite; }
      #sumo-boost-bar .bb-sparks i:nth-child(2) { left:72%; animation-delay:0.2s; }
      #sumo-boost-bar .bb-sparks i:nth-child(3) { left:36%; animation-delay:0.4s; }
      #sumo-boost-bar .bb-sparks i:nth-child(4) { left:56%; animation-delay:0.6s; }

      #sumo-boost-bar .bb-stages { position:relative; display:flex; gap:4px; height:7px; margin-top:4px; }
      #sumo-boost-bar .bb-stage { position:relative; width:26px; overflow:hidden; transform:skewX(-20deg); background:rgba(8,10,14,0.7); box-shadow:inset 0 0 0 1px rgba(255,255,255,0.35); }
      #sumo-boost-bar .bb-stage.bb-danger { box-shadow:inset 0 0 0 1.5px #ff3b3b; }
      #sumo-boost-bar .bb-stage div { height:100%; transform-origin:left; transition:transform 0.09s linear; }
      #sumo-boost-bar .bb-foot { position:relative; display:flex; align-items:center; gap:6px; height:18px; margin-top:5px; }
      #sumo-boost-bar .bb-name { font-size:11px; font-weight:700; letter-spacing:1.2px; text-transform:uppercase; white-space:nowrap; color:rgba(255,255,255,0.85); text-shadow:0 1px 2px #000; }
      #sumo-boost-bar .bb-alert .bb-name { font-size:15px; font-weight:900; color:#ff4d4d; }
      #sumo-boost-bar .bb-key { min-width:18px; height:18px; line-height:18px; padding:0 5px; box-sizing:border-box; border-radius:4px; background:#fff; color:#0b0d12;
        font-size:12px; font-weight:900; text-align:center; white-space:nowrap; }
      #sumo-boost-bar .bb-key:empty { display:none; }

      @keyframes bb-flicker { from { transform:scale(0.97, 0.94) skewX(-2.5deg); } to { transform:scale(1.02, 1.03) skewX(2.5deg); } }
      @keyframes bb-pulse { from { opacity:0.3; } to { opacity:0.85; } }
      @keyframes bb-flash { to { opacity:0.65; } }
      @keyframes bb-alarm { from { opacity:0.15; } to { opacity:1; } }
      @keyframes bb-shake { 25% { transform:translateX(-3px); } 75% { transform:translateX(3px); } }
      @keyframes bb-wave { from { transform:scale(0.3, 0.12); opacity:1; } to { transform:scale(2.6, 0.8); opacity:0; } }
      @keyframes bb-rise { from { transform:translateY(0); opacity:1; } to { transform:translateY(-62px); opacity:0; } }
    </style>
    <div class="bb-box">
      <div class="bb-flames"></div>
      <div class="bb-stages"></div>
      <div class="bb-foot"><div class="bb-key"></div><div class="bb-name"></div></div>
    </div>`
  const el = name => root.querySelector('.bb-' + name)
  const box = el('box'), flames = el('flames'), stages = el('stages')
  const STAGE_COLORS = ['#ff5a1a', '#ff8a1f', '#ffb02e', '#ffe08a']
  const MOOD_COLORS = { cold: '#6f8ba6', broken: '#55555a' }
  let layout = '' // what the flames were made for
  let lastStages = []
  let mountTimer = null

  function setText(name, text) {
    const element = el(name)
    if (element.textContent !== text) element.textContent = text
  }

  function setClass(element, ...names) {
    const className = names.filter(Boolean).map(name => 'bb-' + name).join(' ')
    if (element.className !== className) element.className = className
  }

  function build(view) {
    flames.innerHTML = view.flames.map(() => `<div class="bb-flame">${FLAME}</div>`).join('')
    stages.innerHTML = view.stages.map(() => '<div class="bb-stage"><div></div></div>').join('')
    stages.style.display = view.stages.length ? '' : 'none'
    flames.style.height = (view.flames.length > 1 ? Math.max(FLAME_HEIGHT - 6 * view.flames.length, 40) : FLAME_HEIGHT) + 'px'
    lastStages = []
  }

  function drawFlame(element, { level, stage, mood, sparks }, i) {
    setClass(element, 'flame', 's' + stage, mood, sparks && 'spark')
    let size = level
    if (mood === 'ready') size = Math.max(level, 0.18) // an overheat boost is ready when it is cold
    if (mood === 'fire') size = 0.65 + 0.35 * level // blazes until the end, the stages show what is left
    element.querySelector('g').style.transform = size ? `scale(${0.4 + 0.6 * size}, ${0.12 + 0.88 * size})` : 'scale(0)'
    if (stage > lastStages[i] && (mood === 'charging' || mood === 'ready')) { // a stage further: a little jump
      element.animate([{ transform: 'scale(1)' }, { transform: 'scale(1.18)' }, { transform: 'scale(1)' }], { duration: 260, easing: 'ease-out' })
    }
    lastStages[i] = stage
  }

  function checkCovered() {
    if (!root.classList.contains('bb-open') || !root.isConnected) return
    const others = Array.from(document.querySelectorAll(COVERS), other => other.getBoundingClientRect())
    root.classList.toggle('bb-covered', isCovered(box.getBoundingClientRect(), others))
  }

  function mount() {
    clearTimeout(mountTimer)
    if (root.isConnected) return
    const layer = document.querySelector('.app-uiapps-overlay-wrapper') // above the UI apps, below the game's menus
    if (layer) layer.appendChild(root)
    else mountTimer = setTimeout(mount, 200) // the UI is still loading
  }

  function show(state) {
    const view = describe(state)
    const opening = !!view && !root.classList.contains('bb-open')
    root.classList.toggle('bb-open', !!view)
    if (!view) return
    mount()
    const newLayout = view.kind + view.flames.length
    if (newLayout !== layout) build(view)
    layout = newLayout
    setClass(box, 'box', view.kind, view.flames[0].mood === 'critical' && 'alert')
    setText('name', view.name)
    setText('key', view.key)
    view.flames.forEach((flame, i) => drawFlame(flames.children[i], flame, i))
    view.stages.forEach((stage, i) => {
      const element = stages.children[i]
      setClass(element, 'stage', stage.danger && 'danger')
      const fill = element.firstChild
      fill.style.transform = `scaleX(${stage.level})`
      fill.style.background = MOOD_COLORS[view.flames[0].mood] || (stage.danger ? '#ff3b3b' : view.kind === 'nitrous' ? '#4fa8ff' : STAGE_COLORS[i])
    })
    if (opening) checkCovered()
  }

  const coverTimer = setInterval(checkCovered, COVER_INTERVAL)
  window.sumoBoostBar = {
    show,
    remove() { clearInterval(coverTimer); clearTimeout(mountTimer); root.remove(); delete window.sumoBoostBar }
  }
  show(window.sumoBoostBarData) // sent while this script was loading
})()
