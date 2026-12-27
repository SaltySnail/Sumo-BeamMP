// Tests for the controller buttons of the spectator bar in Client/ui/modules/apps/SumoStages/app.js. Run from the
// repository root: node tests/gamepadSpectate_test.js
const assert = require('assert')
const fs = require('fs')
const vm = require('vm')
const path = require('path')
const source = fs.readFileSync(path.join(__dirname, '..', 'Client/ui/modules/apps/SumoStages/app.js'), 'utf8')

const lua = [], handlers = {}
let directive
vm.runInNewContext(source, {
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

// the hints show while a controller is plugged in
assert.strictEqual(scope.pad.active, false)
handlers.sumoPadState({}, { active: true, style: 'xbox' })
assert.strictEqual(scope.pad.active, true)
assert.ok(/class="ss-pad-hint" ng-if="pad.active"/.test(source))

// the arena vote takes the d-pad for its own cards
state({ active: false }, { name: 'arenaVote', options: ['A', 'B'] })
assert.strictEqual(padCalls().at(-1), bar('false, false'))
assert.ok(lua.includes('extensions.Sumo.setSelectorShown(true)'))
state({ active: true, target: '' })
handlers.$destroy()
assert.strictEqual(padCalls().at(-1), bar('false, false'), 'gone with the app')
console.log('gamepadSpectate: all tests passed')
