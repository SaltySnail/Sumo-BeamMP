// Tests for the arrow keys in Client/ui/modules/apps/SumoStages/app.js. Run from the repository root:
//   node tests/selectorKeys_test.js
const assert = require('assert')
const fs = require('fs')
const vm = require('vm')
const path = require('path')
const root = path.join(__dirname, '..')

function open(cardCount) { // the app with cards in rows of 3
  const lua = []
  const handlers = {}
  let directive
  const cards = Array.from({ length: cardCount }, (_, i) => ({
    getBoundingClientRect: () => ({ left: (i % 3) * 100, top: Math.floor(i / 3) * 100 - (i === 1 ? 3 : 0), width: 90, height: 90 }),
    scrollIntoView() {}
  }))
  const module = { directive(name, def) { directive = def[def.length - 1]() } }
  vm.runInNewContext(fs.readFileSync(path.join(root, 'Client/ui/modules/apps/SumoStages/app.js'), 'utf8'), {
    angular: { module: () => module }, bngApi: { engineLua: cmd => lua.push(cmd) }
  })
  const scope = { $on: (name, fn) => { handlers[name] = fn }, $evalAsync: fn => fn() }
  directive.link(scope, [{ querySelectorAll: () => cards }])
  const stage = (name, extra) => handlers.sumoStageState({}, { me: 'Me', stage: Object.assign({ name, options: cards.map((_, i) => name === 'arenaVote' ? 'A' + i : { model: 'm' + i, description: 'car ' + (i + 1) }) }, extra) })
  const press = (...keys) => { keys.forEach(key => handlers.sumoSelectorKey({}, key)); return scope.focusIndex }
  return { scope, lua, stage, press, destroy: () => handlers.$destroy() }
}

// 1 2 3 / 4 5 6 / 7 8
let app = open(8)
app.stage('arenaVote')
assert.ok(app.lua.includes('extensions.Sumo.setSelectorShown(true)'))
assert.strictEqual(app.scope.focusIndex, 0)
assert.strictEqual(app.press('select'), 1, 'Enter without a highlight only shows it')
assert.ok(!app.lua.some(cmd => cmd.includes('sumoVoteArena')))
assert.strictEqual(app.press('left'), 1)
assert.strictEqual(app.press('up'), 1)
assert.strictEqual(app.press('right'), 2)
assert.strictEqual(app.press('down'), 5, 'a card moved up by the mouse is still in its row')
assert.strictEqual(app.press('up'), 2)
assert.strictEqual(app.press('right', 'right'), 4, 'on to the next row')
assert.strictEqual(app.press('left'), 3)
assert.strictEqual(app.press('down', 'down'), 8, 'the closest one in a shorter row')
assert.strictEqual(app.press('right'), 8)
assert.strictEqual(app.press('down'), 8)
app.stage('arenaVote', { timeLeft: 3 })
assert.strictEqual(app.scope.focusIndex, 8, 'kept when the timer ticks')
app.press('select')
assert.strictEqual(app.lua.at(-1), 'extensions.Sumo.sumoVoteArena(8)')

// the vehicle selection starts fresh, at your own pick
app.stage('vehicleSelect', { picks: { Me: 5 } })
assert.strictEqual(app.scope.focusIndex, 0)
assert.strictEqual(app.press('down'), 5)
assert.strictEqual(app.press('left'), 4)
assert.strictEqual(app.scope.footerText(), 'car 4')
app.press('select')
assert.strictEqual(app.lua.at(-1), 'extensions.Sumo.sumoChooseVehicle(4)')

// the keys go back to the car
app.stage('round')
assert.strictEqual(app.lua.at(-1), 'extensions.Sumo.setSelectorShown(false)')
app.press('right')
assert.strictEqual(app.scope.focusIndex, 0)
app.destroy()
assert.strictEqual(app.lua.at(-1), 'extensions.Sumo.setSelectorShown(false)')

// every selector key has an action
const read = file => JSON.parse(fs.readFileSync(path.join(root, file), 'utf8'))
const actions = read('Client/lua/ge/extensions/core/input/actions/sumo_controls.json')
const bindings = read('Client/settings/inputmaps/keyboard_sumo_controls.json').bindings
bindings.forEach(b => assert.ok(actions[b.action], b.action))
assert.deepStrictEqual(bindings.filter(b => actions[b.action].actionMap === 'SumoSelector').map(b => b.control).sort(), ['down', 'enter', 'left', 'right', 'up'])

const pads = fs.readdirSync(path.join(root, 'Client/settings/inputmaps')).filter(file => /_sumo_controls\.json$/.test(file) && !file.startsWith('keyboard'))
assert.strictEqual(pads.length, 7)
const selectorActions = Object.keys(actions).filter(name => actions[name].actionMap === 'SumoSelector').sort()
pads.forEach(file => assert.deepStrictEqual(read('Client/settings/inputmaps/' + file).bindings.map(b => b.action).sort(), selectorActions, file))
// the stick and triggers keep driving the car
pads.forEach(file => read('Client/settings/inputmaps/' + file).bindings.forEach(b => assert.ok(/^([udlr]pov|btn_a|button1)$/.test(b.control), file + ' ' + b.control)))

console.log('selectorKeys: all tests passed')
