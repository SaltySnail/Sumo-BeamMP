// Tests for Client/ui/modules/sumoBoostBar/sumoBoostBar.js. Run from the repository root:
//   node tests/boostBar_test.js
const assert = require('assert')
const { describe, keyLabel, isCovered, FLAME_COLORS, REACH } = require('../Client/ui/modules/sumoBoostBar/sumoBoostBar.js')

const tank = extra => Object.assign({ kind: 'tank', charges: 1, cells: [0.5], status: 'charging', how: { drive: 40 }, key: 'b', keyboard: true }, extra)
const hot = extra => Object.assign({ kind: 'overheat', cells: [0.5], danger: 0.6, status: 'boosting' }, extra)
const moods = state => describe(state).charges.map(flame => flame.mood).join(' ')
const levels = state => describe(state).stages.map(stage => Number(stage.level.toFixed(3)))

// nothing to show
for (const state of [null, undefined, {}, { kind: 'tank', cells: {} }, { kind: 'tank', cells: [] }]) assert.strictEqual(describe(state), null)

// every kind has its own name, and one tank per charge
const kinds = [
  [tank(), 'One shot', 1],
  [tank({ charges: 0 }), 'Burn', 1],
  [tank({ charges: 2, cells: [1, 0] }), 'Double charge', 2],
  [tank({ charges: 3, cells: [1, 0, 0] }), 'Triple charge', 3],
  [tank({ charges: 5, cells: [1, 0, 0, 0, 0] }), '5 charges', 5],
  [hot(), 'Overheat', 1],
  [{ kind: 'nitrous', cells: [1], status: 'off' }, 'Nitrous', 1]
]
for (const [state, name, charges] of kinds) {
  assert.strictEqual(describe(state).name, name)
  assert.strictEqual(describe(state).charges.length, charges)
  assert.strictEqual(describe(state).shape, name === 'Overheat' ? 'flame' : 'tank')
}

// a Meme Pack boost goes by its own name, but a blown up engine is still a blown up engine
assert.strictEqual(describe(tank({ charges: 3, cells: [1, 0, 0], meme: 'Turbo Sneeze' })).name, 'Turbo Sneeze')
assert.strictEqual(describe(tank({ charges: 3, cells: [1, 0, 0], meme: 'Turbo Sneeze' })).charges.length, 3)
assert.strictEqual(describe(hot({ status: 'broken', meme: 'Belly Flop' })).name, 'Blown up')
assert.strictEqual(describe(tank({ meme: 42 })).name, 'One shot')

// charges in four stages
assert.deepStrictEqual([0, 0.1, 0.25, 0.6, 0.75, 0.99, 1].map(level => describe(tank({ cells: [level] })).charges[0].stage), [0, 0, 1, 2, 3, 3, 4])
assert.strictEqual(describe(tank({ cells: [7] })).charges[0].level, 1, 'never over the end')
// the marks on the tank
assert.deepStrictEqual(describe(tank()).marks, [0.25, 0.5, 0.75])
assert.deepStrictEqual(describe(tank({ charges: 3, cells: [1, 0, 0] })).marks, [], 'the tanks are the stages')
assert.deepStrictEqual(describe(hot()).marks, [], 'the flame has bars below it')
assert.deepStrictEqual(describe(tank()).stages, [])

// burn: the first stage is what it takes to fire
assert.deepStrictEqual(describe(tank({ charges: 0, mark: 0.4 })).marks.map(mark => Number(mark.toFixed(3))), [0.4, 0.6, 0.8])
assert.strictEqual(describe(tank({ charges: 0, mark: 0.4 })).minimum, true)
assert.strictEqual(describe(tank()).minimum, false)
assert.strictEqual(describe(tank({ charges: 0, mark: 0.4, cells: [0.39] })).charges[0].stage, 0)

// overheat: the last stage is the red zone
assert.deepStrictEqual(describe(hot()).stages.map(stage => stage.danger), [false, false, false, true])
assert.deepStrictEqual(levels(hot({ cells: [0.4] })), [1, 1, 0, 0])
assert.deepStrictEqual(levels(hot({ cells: [0.8] })), [1, 1, 1, 0.5])

// the colors are the ones of the flames on the cars
{
  const materials = require('../Client/vehicles/common/boostfx/boostfx.materials.json')
  const colors = Object.entries(materials).map(([name, material]) => [/^mat_ab_([a-z]+)(?:zap|fire)$/.exec(name), material.Stages[0].emissiveFactor])
  for (const [match, factor] of colors) if (match) assert.deepStrictEqual(FLAME_COLORS[match[1]], factor, match[0])
  assert.deepStrictEqual(describe(tank({ flame: 'cyan' })).color, [0, 231, 255])
  assert.deepStrictEqual(describe(hot({ flame: 'green' })).color, [0, 255, 0])
  assert.deepStrictEqual(FLAME_COLORS.heat, [5, 1, 0], 'the older cars have one material')
  assert.deepStrictEqual(describe(tank({ flame: 'slot1', paint: [0.2, 0, 0.1] })).color, [255, 0, 188], 'as bright as the flame')
  assert.deepStrictEqual(describe(tank({ flame: 'slot1', paint: [0, 0, 0] })).color, [230, 230, 230], 'black flames would be invisible')
  const own = [describe(tank()).color, describe(tank({ flame: 'constructor' })).color, describe({ kind: 'nitrous', cells: [1], status: 'off' }).color]
  assert.deepStrictEqual(own[0], own[1], 'unknown')
  assert.notDeepStrictEqual(own[0], own[2], 'nitrous is blue')
}

// what the charges do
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
