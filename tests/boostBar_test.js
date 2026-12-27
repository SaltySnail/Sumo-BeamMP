// Tests for Client/ui/modules/sumoBoostBar/sumoBoostBar.js. Run from the repository root:
//   node tests/boostBar_test.js
const assert = require('assert')
const { describe, keyLabel, isCovered, REACH } = require('../Client/ui/modules/sumoBoostBar/sumoBoostBar.js')

const tank = extra => Object.assign({ kind: 'tank', charges: 1, cells: [0.5], status: 'charging', how: { drive: 40 }, key: 'b', keyboard: true }, extra)
const hot = extra => Object.assign({ kind: 'overheat', cells: [0.5], danger: 0.6, status: 'boosting' }, extra)
const moods = state => describe(state).flames.map(flame => flame.mood).join(' ')
const levels = state => describe(state).stages.map(stage => Number(stage.level.toFixed(3)))

// nothing to show
for (const state of [null, undefined, {}, { kind: 'tank', cells: {} }, { kind: 'tank', cells: [] }]) assert.strictEqual(describe(state), null)

// every kind has its own name, and one flame per charge
const kinds = [
  [tank(), 'One shot', 1],
  [tank({ charges: 0 }), 'Burn', 1],
  [tank({ charges: 2, cells: [1, 0] }), 'Double charge', 2],
  [tank({ charges: 3, cells: [1, 0, 0] }), 'Triple charge', 3],
  [tank({ charges: 5, cells: [1, 0, 0, 0, 0] }), '5 charges', 5],
  [hot(), 'Overheat', 1],
  [{ kind: 'nitrous', cells: [1], status: 'off' }, 'Nitrous', 1]
]
for (const [state, name, flames] of kinds) {
  assert.strictEqual(describe(state).name, name)
  assert.strictEqual(describe(state).flames.length, flames)
  assert.strictEqual(describe(state).stages.length, flames > 1 ? 0 : 4, 'the charges are the stages')
}

// a flame gets hotter in four stages
assert.deepStrictEqual([0, 0.1, 0.25, 0.6, 0.75, 0.99, 1].map(level => describe(tank({ cells: [level] })).flames[0].stage), [0, 0, 1, 2, 3, 3, 4])
assert.deepStrictEqual(levels(tank({ cells: [0.6] })), [1, 1, 0.4, 0])
assert.deepStrictEqual(levels(tank({ cells: [7] })), [1, 1, 1, 1], 'never over the end')

// burn: the first stage is what it takes to fire
assert.deepStrictEqual(levels(tank({ charges: 0, mark: 0.4, cells: [0.2] })), [0.5, 0, 0, 0])
assert.deepStrictEqual(levels(tank({ charges: 0, mark: 0.4, cells: [0.6] })), [1, 1, 0, 0])
assert.strictEqual(describe(tank({ charges: 0, mark: 0.4, cells: [0.39] })).flames[0].stage, 0)

// overheat: the last stage is the red zone
assert.deepStrictEqual(describe(hot()).stages.map(stage => stage.danger), [false, false, false, true])
assert.deepStrictEqual(levels(hot({ cells: [0.4] })), [1, 1, 0, 0])
assert.deepStrictEqual(levels(hot({ cells: [0.8] })), [1, 1, 1, 0.5])

// what the flames do
assert.strictEqual(moods(tank()), 'idle')
assert.strictEqual(moods(tank({ charging: true })), 'charging')
assert.strictEqual(moods(tank({ status: 'ready', cells: [1] })), 'ready')
assert.strictEqual(moods(tank({ status: 'boosting' })), 'fire')
assert.strictEqual(moods(tank({ charges: 0, status: 'ready', cells: [0.5], charging: true })), 'ready')
assert.strictEqual(moods(tank({ charges: 3, status: 'ready', cells: [1, 0.4, 0], charging: true })), 'ready charging idle')
assert.strictEqual(moods(tank({ charges: 3, status: 'boosting', cells: [1, 0.6, 0.3] })), 'ready fire idle', 'the waiting one is not burning')
assert.strictEqual(moods(tank({ charges: 2, status: 'boosting', cells: [1, 1] })), 'ready fire', 'just fired')
assert.strictEqual(moods(tank({ charges: 2, status: 'cooldown', cells: [1, 0.2] })), 'cold cold')
assert.strictEqual(moods(hot({ status: 'critical' })), 'critical')
assert.strictEqual(moods(hot({ status: 'cooldown' })), 'cold')
assert.strictEqual(moods(hot({ status: 'broken' })), 'broken')
assert.deepStrictEqual(['off', 'armed', 'boosting', 'empty'].map(status => moods({ kind: 'nitrous', cells: [0.4], status })), ['idle', 'ready', 'fire', 'idle'])

// no sentences: the name of the boost, or the one thing that can't wait
assert.strictEqual(describe(hot({ status: 'critical', timeLeft: 0.8 })).name, 'Let go!')
assert.strictEqual(describe(hot({ status: 'broken' })).name, 'Blown up')

// the button is there when it does something
assert.strictEqual(describe(tank({ status: 'ready', cells: [1] })).key, 'B')
assert.strictEqual(describe(tank({ status: 'boosting' })).key, '')
assert.strictEqual(describe(tank()).key, '')
assert.strictEqual(describe({ kind: 'nitrous', cells: [0.4], status: 'armed', key: 'btn_x' }).key, 'X')
assert.strictEqual(describe({ kind: 'nitrous', cells: [0], status: 'empty', key: 'btn_x' }).key, '')
assert.strictEqual(keyLabel('space', true), 'SPACE')
assert.strictEqual(keyLabel('button12', false), 'Button 12')
assert.strictEqual(keyLabel(undefined), '')

// stays below the reset prompt of the Sumo layout, also with the flare of a boost
{
  const layout = require('../Client/settings/ui_apps/originalLayouts/default/sumo.uilayout.json')
  const prompt = layout.apps.find(app => app.appName === 'sumoresetbar')
  assert.ok(REACH + 20 <= parseInt(prompt.placement.bottom), `${REACH} px is too close to the reset prompt`)
}
// and makes way for it in a layout of the player's own
{
  const rect = (left, top, right, bottom) => ({ left, top, right, bottom })
  const box = rect(860, 950, 1060, 1070)
  assert.strictEqual(isCovered(box, []), false)
  assert.strictEqual(isCovered(box, [rect(740, 760, 1180, 890)]), false, 'above it')
  assert.strictEqual(isCovered(box, [rect(0, 0, 0, 0)]), false, 'hidden')
  assert.strictEqual(isCovered(box, [rect(740, 960, 1180, 1080)]), true)
}

console.log('boostBar.js: all tests passed')
