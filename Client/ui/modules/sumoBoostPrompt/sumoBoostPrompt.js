// Popup that asks players with a controller to pick a button for the boost of the holiday cars.
// SumoBoostPrompt.lua loads this script, decides what it shows and saves the button. This only draws the popup and
// finds out which button was pressed. Tests: tests/boostPrompt_test.js
(function () {
  const LABELS = {
    btn_a: 'A', btn_b: 'B', btn_x: 'X', btn_y: 'Y', btn_l: 'LB', btn_r: 'RB', btn_start: 'Start', btn_back: 'Back',
    btn_lt: 'Left stick press', btn_rt: 'Right stick press',
    upov: 'D-pad up', dpov: 'D-pad down', lpov: 'D-pad left', rpov: 'D-pad right'
  }

  function buttonLabel(control) {
    const numbered = /^button(\d+)$/.exec(control)
    return LABELS[control] || (numbered ? 'Button ' + numbered[1] : String(control))
  }

  // Gets the game's raw input events, returns the control once a button of the device was pressed and released,
  // or 'cancel' for escape. Acting on the release keeps the button from also doing its normal thing in the game.
  class ButtonListener {
    constructor(device) {
      this.device = device
      this.pressed = new Set()
    }

    feed(data) {
      if (!data || typeof data.control !== 'string') return null
      const control = data.control.split(' ').pop() // "btn_l btn_x" when btn_l is a modifier
      const isCancel = String(data.devName).startsWith('keyboard') && control === 'escape'
      const isButton = data.devName === this.device && (data.controlType === 'button' || data.controlType === 'pov')
      if (!isCancel && !isButton) return null
      const key = isCancel ? 'cancel' : control
      if (data.value > 0) {
        this.pressed.add(key)
        return null
      }
      return this.pressed.has(key) ? key : null
    }
  }

  // Title, text and buttons ([answer, label]) of every state, null when hidden
  function texts(data) {
    const later = ['later', 'Not now']
    const label = buttonLabel(data.control)
    switch (data.state) {
      case 'ask': return {
        title: 'Boost cars are on this server',
        sub: (data.note ? data.note + ' ' : '') + `${data.deviceName || 'Your controller'} has no boost button yet.`,
        buttons: [['pick', 'Pick a button'], later, ['never', "Don't ask again"]]
      }
      case 'listening': return {
        title: 'Press a button for the boost',
        sub: 'Any button or the d-pad. Esc to cancel.',
        buttons: [['cancel', 'Cancel']]
      }
      case 'taken': return {
        title: `Use ${label} for the boost?`,
        sub: `${label} is also ${[].concat(data.takenBy || []).join(', ')}.`,
        buttons: [['use', 'Use it anyway'], ['pick', 'Pick another'], later]
      }
      case 'done': return { title: `\u2714 Boost is on ${label}`, sub: 'You can change it in Options > Controls.', buttons: [] }
      case 'failed': return { title: "\u2716 Couldn't save the button", sub: 'Set it in Options > Controls instead: "Use Project Academy Afterburner".', buttons: [] }
    }
    return null
  }

  if (typeof document === 'undefined') { // tests
    module.exports = { ButtonListener, buttonLabel, texts }
    return
  }

  if (window.sumoBoostPrompt) window.sumoBoostPrompt.remove() // an older version
  const root = document.createElement('div')
  root.id = 'sumo-boost-prompt'
  root.innerHTML = `
    <style>
      #sumo-boost-prompt { display:none; position:absolute; top:14%; left:0; right:0; justify-content:center; pointer-events:none;
        font-family:Roboto, sans-serif; color:#fff; user-select:none; }
      .ui-apps-overlay ~ #sumo-boost-prompt.bp-open { display:flex; } /* the game removes .ui-apps-overlay to hide the apps */
      #sumo-boost-prompt .bp-box { width:440px; max-width:90%; padding:14px 18px 16px; box-sizing:border-box; text-align:center; pointer-events:auto;
        background:linear-gradient(180deg, rgba(8,10,14,0.92), rgba(8,10,14,0.8)); border-top:3px solid #f5a623; }
      #sumo-boost-prompt .bp-done { border-top-color:#4cd964; }
      #sumo-boost-prompt .bp-failed { border-top-color:#ff4d4d; }
      #sumo-boost-prompt .bp-title { font-size:22px; line-height:1.2; font-weight:900; text-transform:uppercase; letter-spacing:1px; }
      #sumo-boost-prompt .bp-sub { font-size:15px; line-height:1.35; opacity:0.85; margin-top:5px; overflow-wrap:anywhere; }
      #sumo-boost-prompt .bp-bar { height:6px; margin-top:12px; background:rgba(255,255,255,0.14); }
      #sumo-boost-prompt .bp-bar > div { height:100%; background:#f5a623; animation:bp-empty linear forwards; }
      #sumo-boost-prompt .bp-buttons { display:flex; justify-content:center; flex-wrap:wrap; gap:8px; margin-top:14px; }
      #sumo-boost-prompt .bp-buttons:empty { display:none; }
      #sumo-boost-prompt button { padding:8px 14px; border:0; border-radius:3px; font:500 15px Roboto, sans-serif; color:#fff;
        background:rgba(255,255,255,0.16); cursor:pointer; }
      #sumo-boost-prompt button:hover { background:rgba(255,255,255,0.28); }
      #sumo-boost-prompt button:first-child:not(:only-child) { background:#f5a623; color:#14100a; font-weight:700; }
      #sumo-boost-prompt button:first-child:not(:only-child):hover { background:#ffbb47; }
      @keyframes bp-empty { from { width:100%; } to { width:0; } }
    </style>
    <div class="bp-box"></div>`
  const box = root.querySelector('.bp-box')
  let listener = null
  let mountTimer = null

  // Quotes are escaped the same way in JSON and Lua, and Lua checks what it gets
  function callLua(method, value) {
    window.bngApi.engineLua(`if SumoBoostPrompt then SumoBoostPrompt.${method}(${JSON.stringify(value)}) end`)
  }

  function onRawInput(data) {
    const result = listener && listener.feed(data)
    if (!result) return
    stopListening()
    if (result === 'cancel') callLua('answer', 'cancel')
    else callLua('captured', result)
  }

  function stopListening() {
    if (listener) window.bridge.events.off('RawInputChanged', onRawInput)
    listener = null
  }

  function addElement(parent, tag, className, text) {
    const element = document.createElement(tag)
    element.className = className
    element.textContent = text // device names come from the hardware, never use them as HTML
    parent.appendChild(element)
    return element
  }

  function mount() {
    clearTimeout(mountTimer)
    if (root.isConnected) return
    const layer = document.querySelector('.app-uiapps-overlay-wrapper') // above the UI apps, below the game's menus
    if (layer) layer.appendChild(root)
    else mountTimer = setTimeout(mount, 200) // the UI is still loading
  }

  function show(data) {
    stopListening()
    const content = texts(data)
    root.classList.toggle('bp-open', !!content)
    box.textContent = ''
    if (!content) return
    mount()
    box.className = 'bp-box bp-' + data.state
    addElement(box, 'div', 'bp-title', content.title)
    addElement(box, 'div', 'bp-sub', content.sub)
    if (data.state === 'listening') {
      const bar = addElement(addElement(box, 'div', 'bp-bar', ''), 'div', '', '')
      bar.style.animationDuration = data.seconds + 's'
      listener = new ButtonListener(data.device)
      window.bridge.events.on('RawInputChanged', onRawInput)
    }
    const buttons = addElement(box, 'div', 'bp-buttons', '')
    content.buttons.forEach(([answer, label]) => {
      const button = addElement(buttons, 'button', '', label)
      button.tabIndex = -1 // a controller button must not click it
      button.onclick = () => callLua('answer', answer)
    })
  }

  window.sumoBoostPrompt = {
    show,
    remove() { stopListening(); clearTimeout(mountTimer); root.remove(); delete window.sumoBoostPrompt }
  }
  if (window.sumoBoostPromptData) show(window.sumoBoostPromptData) // sent while this script was loading
})()
