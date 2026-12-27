// Tests for a controller in the ctrl+s menu, Client/ui/modules/apps/SumoMenu/app.js. Run from the repository root:
//   node tests/gamepadMenu_test.js
const assert = require('assert')
const fs = require('fs')
const vm = require('vm')
const path = require('path')
const source = fs.readFileSync(path.join(__dirname, '..', 'Client/ui/modules/apps/SumoMenu/app.js'), 'utf8')

// The menu as it is laid out on the screen, top to bottom (x, y, width, height)
function item(key, left, top, width, height) {
  return { key, clicks: 0, disabled: false, rect: { left, top, width, height },
    getAttribute: () => key, getBoundingClientRect() { return this.rect }, click() { this.clicks++ }, scrollIntoView() {} }
}
let items = [
  item('join', 0, 0, 300, 50),
  item('scores', 0, 60, 80, 20),
  item('spec-prev', 0, 100, 36, 36), item('spec-next', 264, 100, 36, 36),
  item('player:Ann', 0, 140, 50, 20), item('player:Bob', 60, 140, 50, 20), item('player:Cid', 120, 140, 50, 20),
  item('freecam', 0, 170, 300, 30),
  item('auto', 0, 210, 300, 50),
  item('rules', 0, 270, 300, 20),
]
const hidden = item('admin', 0, 0, 0, 0) // ng-if'd away: no size
const lua = [], handlers = {}, listeners = {}
let directive
vm.runInNewContext(source, {
  angular: { module: () => ({ directive(name, def) { directive = def[def.length - 1]((fn, delay, apply) => fn()) } }) },
  bngApi: { engineLua: cmd => lua.push(cmd) }
})
const scope = { $on: (name, fn) => { (handlers[name] = handlers[name] || []).push(fn) }, $evalAsync: fn => fn() }
const root = { querySelectorAll: sel => { assert.strictEqual(sel, '[data-pad]'); return items.concat([hidden]) },
  addEventListener: (name, fn) => { listeners[name] = fn } }
directive.link(scope, [root])
const fire = (name, data) => (handlers[name] || []).forEach(fn => fn({}, data))
const press = (...keys) => { keys.forEach(key => fire('sumoPadKey', key)); return scope.pad.focus }

assert.ok(lua.includes('if extensions.SumoGamepad then extensions.SumoGamepad.setMenuShown(true) end'), 'tells Lua it is open')
fire('sumoMenuState', { target: 'Bob', alive: ['Ann', 'Bob', 'Cid'], status: 'eliminated', gameRunning: true })
assert.strictEqual(scope.pad.active, false)
assert.strictEqual(scope.padOn('join'), false, 'no highlight with the mouse')

// opened with L3: the player you spectate is highlighted
fire('sumoPadState', { active: true, style: 'xbox' })
assert.strictEqual(scope.pad.focus, 'player:Bob')
assert.ok(scope.padOn('player:Bob'))
assert.strictEqual(scope.padButton('select'), 'A')
assert.strictEqual(scope.padSelectText(), 'Spectate')

assert.strictEqual(press('right'), 'player:Cid')
assert.strictEqual(press('right'), 'player:Cid', 'stays at the end of the row')
assert.strictEqual(press('left', 'left'), 'player:Ann')
assert.strictEqual(press('left'), 'player:Ann')
assert.strictEqual(press('up'), 'spec-prev', 'the closest arrow above')
assert.strictEqual(press('right'), 'spec-next')
assert.strictEqual(press('down'), 'player:Cid', 'the closest player below')
assert.strictEqual(press('down'), 'freecam')
assert.strictEqual(scope.padSelectText(), 'Free camera')
assert.strictEqual(press('down', 'down', 'down'), 'rules', 'the admin button is not on the screen')
assert.strictEqual(press('up', 'up', 'up', 'up'), 'spec-prev', 'Cid is a bit closer to the left arrow')
assert.strictEqual(press('up'), 'scores')
assert.strictEqual(press('up', 'up'), 'join')
assert.strictEqual(press('next', 'next', 'next'), 'spec-next', 'the stick goes through everything in order')
assert.strictEqual(press('previous'), 'spec-prev')

// A clicks the highlighted item
press('right', 'down', 'left')
assert.strictEqual(scope.pad.focus, 'player:Bob')
press('select')
assert.strictEqual(items.find(i => i.key === 'player:Bob').clicks, 1, 'A spectates Bob')

// back to free camera: the button goes away, the highlight goes back to a player
press('down')
assert.strictEqual(scope.pad.focus, 'freecam')
press('select')
assert.strictEqual(items.find(i => i.key === 'freecam').clicks, 1)
items = items.filter(i => i.key !== 'freecam')
fire('sumoMenuState', { target: '', alive: ['Ann', 'Bob', 'Cid'], status: 'eliminated', gameRunning: true })
assert.strictEqual(scope.pad.focus, 'player:Ann', 'first player when spectating nobody')

// a disabled arrow is skipped
items.find(i => i.key === 'spec-prev').disabled = true
assert.strictEqual(press('up'), 'spec-next')
assert.strictEqual(press('left'), 'spec-next')

// the mouse hides the highlight and tells Lua, the next button press only shows it again
listeners.mousemove()
assert.strictEqual(scope.pad.active, false)
assert.strictEqual(lua.at(-1), 'if extensions.SumoGamepad then extensions.SumoGamepad.setMouseUsed() end')
const count = lua.length
listeners.mousemove()
assert.strictEqual(lua.length, count, 'only once')
scope.pad.focus = null
press('down')
assert.strictEqual(scope.pad.active, true)
assert.strictEqual(scope.pad.focus, 'player:Ann', 'the first press only shows the highlight')
press('select')
assert.strictEqual(items.find(i => i.key === 'player:Ann').clicks, 1)

// PlayStation button names
fire('sumoPadState', { active: true, style: 'playstation' })
assert.strictEqual(scope.padButton('select'), '\u2715')
assert.strictEqual(scope.padButton('back'), '\u25CB')

fire('$destroy')
assert.strictEqual(lua.at(-1), 'if extensions.SumoGamepad then extensions.SumoGamepad.setMenuShown(false) end')

// every button of the menu can be reached, and the footer shows the buttons while the controller is in use
;['prompt-join', 'prompt-watch', 'join', 'scores', 'spec-prev', 'spec-next', 'player:{{name}}', 'freecam', 'auto', 'rules', 'admin']
  .forEach(key => assert.ok(source.includes(`data-pad="${key}"`), key))
assert.ok(/class="sm-pad-hint" ng-if="pad.active"/.test(source))
assert.ok(/class="sm-hint" ng-if="!pad.active"/.test(source))
console.log('gamepadMenu: all tests passed')
