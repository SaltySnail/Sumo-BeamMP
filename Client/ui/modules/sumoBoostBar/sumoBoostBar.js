// The boost of the player's car, at the bottom centre: which kind it is, how it charges and whether it can fire.
// Not a UI app, because between rounds players have their own app layout. SumoBoostBar.lua loads this script and calls
// window.sumoBoostBar.show with the state from SumoBoostState.lua, null hides it. Tests: tests/boostBar_test.js
(function () {
  const BOTTOM = 24 // px
  const GAP = 10 // px to what the bar has to stay clear of
  const PLACE_INTERVAL = 300 // ms
  const AVOID = '.beammpChat, .beammpChat2 .chat-window, .simple-powertrain-control, .srp-box' // chat, the round powertrain buttons, the reset prompt

  const LABELS = {
    btn_a: 'A', btn_b: 'B', btn_x: 'X', btn_y: 'Y', btn_l: 'LB', btn_r: 'RB', btn_start: 'Start', btn_back: 'Back',
    btn_lt: 'Left stick', btn_rt: 'Right stick', triggerl: 'LT', triggerr: 'RT',
    upov: 'D-pad up', dpov: 'D-pad down', lpov: 'D-pad left', rpov: 'D-pad right'
  }
  const COLORS = { shot: '#ffc62e', burn: '#ff7a2f', charges: '#35d0ff', overheat: '#7be04a', nitrous: '#6f97ff' }
  const CHARGE_NAMES = { 2: 'Double charge', 3: 'Triple charge' }
  const DANGER = '#ff4d4d'

  function keyLabel(control, keyboard) {
    if (!control) return ''
    const numbered = /^button(\d+)$/.exec(control)
    if (numbered) return 'Button ' + numbered[1]
    if (LABELS[control]) return LABELS[control]
    const text = String(control).replace(/_/g, ' ')
    return keyboard ? text.toUpperCase() : text.charAt(0).toUpperCase() + text.slice(1)
  }

  function kindOf(state) {
    if (state.kind !== 'tank') return state.kind
    return state.charges > 1 ? 'charges' : state.charges === 1 ? 'shot' : 'burn'
  }

  function nameOf(kind, state) {
    if (kind === 'charges') return CHARGE_NAMES[state.charges] || state.charges + ' charges'
    return { shot: 'One shot', burn: 'Burn', overheat: 'Overheat', nitrous: 'Nitrous' }[kind]
  }

  // "Drive faster than 40 km/h, drift or jump to charge"
  function howToCharge(how) {
    const ways = []
    if (how && how.drive) ways.push(`drive faster than ${how.drive} km/h`)
    if (how && how.drift) ways.push('drift')
    if (how && how.jump) ways.push('jump')
    if (how && how.brake) ways.push('brake hard')
    if (!ways.length) return ''
    const last = ways.pop()
    const text = (ways.length ? ways.join(', ') + ' or ' : '') + last + ' to charge'
    return text.charAt(0).toUpperCase() + text.slice(1)
  }

  function hintOf(kind, state, full) {
    const { status } = state
    if (kind === 'overheat') {
      if (status === 'broken') return 'You held it too long. Repair the car'
      if (status === 'critical') return 'The engine is about to blow up'
      if (status === 'cooldown') return 'Cooling down'
      return status === 'boosting' ? 'Let go before the red' : 'Hold to boost, let go before the red'
    }
    if (kind === 'nitrous') {
      return { off: 'Press to arm it', armed: 'Used at full throttle', boosting: 'Using the bottle', empty: 'The bottle is empty' }[status] || ''
    }
    if (status === 'boosting') return 'Braking throws this charge away'
    if (status === 'charging') return howToCharge(state.how)
    if (kind === 'burn') return 'Hold to boost'
    if (kind === 'shot') return 'Press to fire'
    const loaded = state.cells.reduce((sum, level) => sum + level, 0)
    if (state.super && loaded > 1) return 'Press for one, double-tap for all'
    return full ? 'Press to fire one' : 'Press to fire one. ' + howToCharge(state.how)
  }

  // What to draw for a state of SumoBoostState.lua, null for nothing
  function describe(state) {
    if (!state || !Array.isArray(state.cells) || !state.cells.length) return null
    const kind = kindOf(state)
    const full = state.cells.every(level => level >= 1)
    const seconds = state.timeLeft > 0 ? ' ' + Number(state.timeLeft).toFixed(1) : ''
    const status = {
      charging: state.charging ? 'Charging' : 'Not ready',
      ready: 'Ready',
      boosting: 'Boosting',
      critical: 'Let go!' + seconds,
      cooldown: 'Wait' + seconds,
      broken: 'Blown up',
      off: 'Off',
      armed: 'Armed',
      empty: 'Empty'
    }[state.status] || ''
    const usable = ['ready', 'off', 'armed'].includes(state.status)
    return {
      kind,
      name: nameOf(kind, state),
      color: COLORS[kind],
      cells: state.cells.map(level => Math.min(Math.max(Number(level) || 0, 0), 1)),
      mark: state.mark || null,
      danger: state.danger || null,
      status,
      mood: ['critical', 'broken', 'empty'].includes(state.status) ? 'bad'
        : state.status === 'boosting' ? 'boost'
          : state.status === 'ready' || state.status === 'armed' ? 'ready' : 'wait',
      critical: state.status === 'critical',
      charging: !!state.charging,
      key: usable ? keyLabel(state.key, state.keyboard) : '',
      hint: hintOf(kind, state, full)
    }
  }

  // The distance to the bottom that keeps the bar clear of the others. box: {left, right, height}
  function placeAbove(box, others, screenHeight) {
    let bottom = BOTTOM
    const inTheWay = others
      .filter(other => other.right > other.left && other.bottom > other.top && other.right > box.left - GAP && other.left < box.right + GAP)
      .sort((a, b) => b.bottom - a.bottom)
    for (const other of inTheWay) {
      const boxBottom = screenHeight - bottom
      if (other.top - GAP < boxBottom && other.bottom + GAP > boxBottom - box.height) bottom = screenHeight - other.top + GAP
    }
    return bottom > screenHeight / 2 ? BOTTOM : bottom // never in the middle of the view
  }

  if (typeof document === 'undefined') { // tests
    module.exports = { describe, keyLabel, howToCharge, placeAbove }
    return
  }

  const ICONS = { // 24x24
    shot: '<path d="M13.5 1 4 14h6.5L9 23l10-13.5h-6.8z"/>',
    burn: '<path d="M12.5 1c1 4-5.500 6.500-5.500 13a5.500 5.500 0 0 0 1.700 4c-.2-3 1.800-4.500 3.300-6.500 1.500 2 3.500 3.500 3.300 6.500a5.500 5.500 0 0 0 2.700-5c0-2-.8-3.500-1.700-4.800-.3 1.500-1 2.300-2 2.800.5-4-.2-7.500-1.800-10zM12 15.500c-1.300 1.700-2 2.700-2 4.200a2 2 0 0 0 4 0c0-1.500-.7-2.500-2-4.200z"/>',
    charges: '<path d="M2 4h5v16H2zM9.500 4h5v16h-5zM17 4h5v16h-5z"/>',
    overheat: '<path d="M10 2a3 3 0 0 0-3 3v8.300a5.500 5.500 0 1 0 6 0V5a3 3 0 0 0-3-3zm-1 5h2v7.500a3.500 3.500 0 1 1-2 0zM16 4h5v2h-5zM16 8h4v2h-4zM16 12h3v2h-3z"/>',
    nitrous: '<path d="M10 1h4v3h-4zM9 5h6c2 1 3 2.500 3 5v11a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2V10c0-2.500 1-4 3-5zm0 7v6h6v-6z"/>'
  }

  if (window.sumoBoostBar) window.sumoBoostBar.remove() // an older version
  const root = document.createElement('div')
  root.id = 'sumo-boost-bar'
  root.innerHTML = `
    <style>
      #sumo-boost-bar { --color:#fff; display:none; position:absolute; left:0; right:0; bottom:${BOTTOM}px; justify-content:center;
        pointer-events:none; user-select:none; font-family:Roboto, sans-serif; color:#fff; transition:bottom 0.2s; }
      .ui-apps-overlay ~ #sumo-boost-bar.bb-open { display:flex; } /* the game removes .ui-apps-overlay to hide the apps */
      #sumo-boost-bar .bb-box { width:420px; max-width:90%; box-sizing:border-box; padding:9px 14px 10px; border-top:3px solid var(--color);
        background:linear-gradient(180deg, rgba(8,10,14,0.88), rgba(8,10,14,0.7)); }
      #sumo-boost-bar .bb-top { display:flex; align-items:center; height:28px; }
      #sumo-boost-bar .bb-icon { width:24px; height:24px; margin-right:8px; fill:var(--color); flex:none; }
      #sumo-boost-bar .bb-name { font-size:17px; font-weight:900; letter-spacing:1px; text-transform:uppercase; white-space:nowrap; color:var(--color); }
      #sumo-boost-bar .bb-status { margin-left:auto; font-size:17px; font-weight:900; letter-spacing:1px; text-transform:uppercase; white-space:nowrap;
        font-variant-numeric:tabular-nums; }
      #sumo-boost-bar .bb-key { margin-left:8px; padding:0 8px; min-width:24px; box-sizing:border-box; height:24px; line-height:24px; border-radius:4px; background:#fff; color:#0b0d12;
        font-size:15px; font-weight:900; text-align:center; white-space:nowrap; }
      #sumo-boost-bar .bb-key:empty { display:none; }
      #sumo-boost-bar .bb-wait .bb-status { color:rgba(255,255,255,0.6); }
      #sumo-boost-bar .bb-boost .bb-status { color:var(--color); }
      #sumo-boost-bar .bb-bad .bb-status { color:${DANGER}; }

      #sumo-boost-bar .bb-cells { display:flex; gap:5px; margin-top:7px; }
      #sumo-boost-bar .bb-cell { position:relative; flex:1; height:18px; background:rgba(255,255,255,0.14); overflow:hidden; }
      #sumo-boost-bar .bb-fill { position:absolute; left:0; top:0; bottom:0; width:100%; transform-origin:left; transform:scaleX(0);
        background:var(--color); opacity:0.6; transition:transform 0.07s linear, opacity 0.15s; }
      #sumo-boost-bar .bb-full .bb-fill, #sumo-boost-bar .bb-ready .bb-one .bb-fill, #sumo-boost-bar .bb-boost .bb-fill { opacity:1; }
      #sumo-boost-bar .bb-charging .bb-next .bb-fill { opacity:0.85; }
      #sumo-boost-bar .bb-charging .bb-next::after { content:''; position:absolute; inset:0; width:40%;
        background:linear-gradient(90deg, transparent, rgba(255,255,255,0.45), transparent); animation:bb-sweep 0.9s linear infinite; }
      #sumo-boost-bar .bb-mark { position:absolute; top:0; bottom:0; width:3px; margin-left:-1px; background:#fff; }
      #sumo-boost-bar .bb-danger { position:absolute; top:0; right:0; bottom:0; border-left:2px solid ${DANGER};
        background:repeating-linear-gradient(135deg, rgba(255,77,77,0.6) 0 6px, rgba(255,77,77,0.25) 6px 12px); }
      #sumo-boost-bar .bb-bad .bb-fill { background:${DANGER}; opacity:1; }
      #sumo-boost-bar .bb-hint { margin-top:6px; font-size:14px; line-height:18px; min-height:18px; color:rgba(255,255,255,0.85); }

      #sumo-boost-bar .bb-critical { border-top-color:${DANGER}; animation:bb-alarm 0.3s linear infinite; }
      @keyframes bb-sweep { from { transform:translateX(-100%); } to { transform:translateX(250%); } }
      @keyframes bb-alarm { 50% { background-color:rgba(255,30,30,0.55); } }
    </style>
    <div class="bb-box">
      <div class="bb-top">
        <svg class="bb-icon" viewBox="0 0 24 24" fill-rule="evenodd"></svg>
        <div class="bb-name"></div><div class="bb-status"></div><div class="bb-key"></div>
      </div>
      <div class="bb-cells"></div>
      <div class="bb-hint"></div>
    </div>`
  const el = name => root.querySelector('.bb-' + name)
  const box = el('box'), icon = el('icon'), cells = el('cells')
  let layout = '' // what the cells were made for
  let mountTimer = null

  function setText(name, text) {
    const element = el(name)
    if (element.textContent !== text) element.textContent = text
  }

  function addPart(parent, name) {
    const part = document.createElement('div')
    part.className = 'bb-' + name
    parent.appendChild(part)
    return part
  }

  function buildCells(view) {
    icon.innerHTML = ICONS[view.kind]
    root.style.setProperty('--color', view.color)
    cells.textContent = ''
    view.cells.forEach(() => {
      const cell = addPart(cells, 'cell')
      if (view.danger) addPart(cell, 'danger').style.left = view.danger * 100 + '%'
      addPart(cell, 'fill')
      if (view.mark) addPart(cell, 'mark').style.left = view.mark * 100 + '%'
    })
  }

  function place() {
    if (!root.classList.contains('bb-open') || !root.parentNode) return
    const screen = root.parentNode.getBoundingClientRect()
    const { left, right, height } = box.getBoundingClientRect()
    if (!height) return
    const others = Array.from(document.querySelectorAll(AVOID), other => other.getBoundingClientRect())
    root.style.bottom = placeAbove({ left, right, height }, others, screen.height || window.innerHeight) + 'px'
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
    const newLayout = [view.kind, view.cells.length, view.mark, view.danger].join()
    if (newLayout !== layout) buildCells(view)
    layout = newLayout
    const className = ['bb-box', 'bb-' + view.mood, view.critical && 'bb-critical', view.charging && 'bb-charging'].filter(Boolean).join(' ')
    if (box.className !== className) box.className = className
    setText('name', view.name)
    setText('status', view.status)
    setText('key', view.key)
    setText('hint', view.hint)
    const next = view.cells.findIndex(level => level < 1) // the one that is charging
    view.cells.forEach((level, i) => {
      const cell = cells.children[i]
      cell.classList.toggle('bb-full', level >= 1)
      cell.classList.toggle('bb-next', i === next)
      cell.classList.toggle('bb-one', view.cells.length === 1)
      cell.querySelector('.bb-fill').style.transform = `scaleX(${level})`
    })
    if (opening) place()
  }

  const placeTimer = setInterval(place, PLACE_INTERVAL)
  window.sumoBoostBar = {
    show,
    remove() { clearInterval(placeTimer); clearTimeout(mountTimer); root.remove(); delete window.sumoBoostBar }
  }
  show(window.sumoBoostBarData) // sent while this script was loading
})()
