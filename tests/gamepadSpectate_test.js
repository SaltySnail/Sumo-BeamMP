// Tests for the controller buttons of the spectator bar in Client/ui/modules/apps/SumoStages/app.js. Run from the
// repository root: node tests/gamepadSpectate_test.js
const assert = require('assert')
const fs = require('fs')
const vm = require('vm')
const path = require('path')
const source = fs.readFileSync(path.join(__dirname, '..', 'Client/ui/modules/apps/SumoStages/app.js'), 'utf8')

const lua = [], handlers = {}, listeners = {}, timers = []
let directive
vm.runInNewContext(source, {
  window: { addEventListener: (name, fn) => { listeners[name] = fn }, removeEventListener: (name) => { delete listeners[name] } },
  setTimeout: (fn, ms) => { const t = { fn, ms, cleared: false }; timers.push(t); return t },
  clearTimeout: t => { if (t) t.cleared = true },
  angular: { module: () => ({ directive(name, def) { directive = def[def.length - 1]() } }) },
  bngApi: { engineLua: cmd => lua.push(cmd) }
})
const scope = { $on: (name, fn) => { handlers[name] = fn }, $evalAsync: fn => fn() }
directive.link(scope, [{ querySelectorAll: () => [] }])
const bar = shown => `if extensions.SumoGamepad then extensions.SumoGamepad.setBarShown(${shown}) end`
const padCalls = () => lua.filter(cmd => cmd.includes('SumoGamepad'))
const state = (spectator, stage) => handlers.sumoStageState({}, { me: 'Me', stage: stage || { name: 'round' }, spectator })

state({ active: false })
assert.deepStrictEqual(padCalls(), [bar('false, false')], 'no bar')
state({ active: true, target: '', alive: ['Ann', 'Bob'] })
assert.strictEqual(lua.at(-1), bar('true, false'), 'the bar on the free camera')
state({ active: true, target: '', alive: ['Ann', 'Bob'], aliveCount: 2 })
assert.strictEqual(padCalls().length, 2, 'not again on every update')
state({ active: true, target: 'Ann', alive: ['Ann', 'Bob'] })
assert.strictEqual(lua.at(-1), bar('true, true'), 'following Ann')
state({ active: true, target: 'Bob', alive: ['Ann', 'Bob'] })
assert.strictEqual(padCalls().length, 3, 'following somebody else changes nothing')

// the glyphs show for a while after a d-pad press, and go with the mouse or a key
assert.strictEqual(scope.pad.active, false)
handlers.sumoPadState({}, { seconds: 8 })
assert.strictEqual(scope.pad.active, true)
assert.strictEqual(timers.length, 1)
assert.strictEqual(timers[0].ms, 8000)
handlers.sumoPadState({}, { seconds: 8 })
assert.strictEqual(timers.filter(t => !t.cleared).length, 1, 'a new press starts the timer again')
timers.find(t => !t.cleared).fn()
assert.strictEqual(scope.pad.active, false, 'gone after the time')
handlers.sumoPadState({}, { seconds: 8 })
listeners.mousemove()
assert.strictEqual(scope.pad.active, false, 'gone when the mouse moves')
handlers.sumoPadState({}, { seconds: 8 })
listeners.keydown()
assert.strictEqual(scope.pad.active, false, 'gone with a key')
const before = timers.length
listeners.mousemove()
assert.strictEqual(timers.length, before)
// small glyphs next to the buttons, no row of their own; the side ones keep their space
assert.ok(!/ss-pad-hint|ss-pad-key/.test(source), 'no hint row')
assert.strictEqual((source.match(/<svg class="ss-dpad/g) || []).length, 3, 'left, right and down')
assert.strictEqual((source.match(/ng-class="\{'ss-dpad-off': !pad.active\}"/g) || []).length, 2)
assert.ok(/<button class="ss-button" ng-if="spectator.target" ng-click="freeCam\(\)"><svg class="ss-dpad" ng-if="pad.active"/.test(source))

// the arena vote takes the d-pad for its own cards
state({ active: false }, { name: 'arenaVote', options: ['A', 'B'] })
assert.strictEqual(padCalls().at(-1), bar('false, false'))
assert.ok(lua.includes('extensions.Sumo.setSelectorShown(true)'))
state({ active: true, target: '' })
handlers.$destroy()
assert.strictEqual(padCalls().at(-1), bar('false, false'), 'gone with the app')
assert.deepStrictEqual(Object.keys(listeners), [], 'listeners removed')
console.log('gamepadSpectate: all tests passed')
