// Tests for Client/ui/modules/sumoBoostBar/sumoBoostBar.js. Run from the repository root:
//   node tests/boostBar_test.js
const assert = require('assert')
const { describe, keyLabel, howToCharge, placeAbove } = require('../Client/ui/modules/sumoBoostBar/sumoBoostBar.js')

const tank = extra => Object.assign({ kind: 'tank', charges: 1, cells: [0.5], status: 'charging', how: { drive: 40 }, key: 'b', keyboard: true }, extra)

// nothing to show
for (const state of [null, undefined, {}, { kind: 'tank', cells: {} }, { kind: 'tank', cells: [] }]) assert.strictEqual(describe(state), null)

// every kind has its own name and color
const kinds = [
  [tank(), 'One shot'],
  [tank({ charges: 0 }), 'Burn'],
  [tank({ charges: 2, cells: [1, 0] }), 'Double charge'],
  [tank({ charges: 3, cells: [1, 0, 0] }), 'Triple charge'],
  [tank({ charges: 5, cells: [1, 0, 0, 0, 0] }), '5 charges'],
  [{ kind: 'overheat', cells: [0], danger: 0.6, status: 'ready' }, 'Overheat'],
  [{ kind: 'nitrous', cells: [1], status: 'off' }, 'Nitrous']
]
for (const [state, name] of kinds) assert.strictEqual(describe(state).name, name)
assert.strictEqual(new Set(kinds.map(([state]) => describe(state).color)).size, 5)

// how to charge comes from the car
assert.strictEqual(howToCharge({ drive: 40 }), 'Drive faster than 40 km/h to charge')
assert.strictEqual(howToCharge({ drift: true, jump: true }), 'Drift or jump to charge')
assert.strictEqual(howToCharge({ drive: 18, drift: true, jump: true, brake: true }), 'Drive faster than 18 km/h, drift, jump or brake hard to charge')
assert.strictEqual(howToCharge(undefined), '')

// status, hint and button
assert.deepStrictEqual(describe(tank()), {
  kind: 'shot', name: 'One shot', color: '#ffc62e', cells: [0.5], mark: null, danger: null, status: 'Not ready', mood: 'wait',
  critical: false, charging: false, key: '', hint: 'Drive faster than 40 km/h to charge'
})
assert.strictEqual(describe(tank({ charging: true })).status, 'Charging')
{
  const ready = describe(tank({ status: 'ready', cells: [1] }))
  assert.deepStrictEqual([ready.status, ready.key, ready.hint, ready.mood], ['Ready', 'B', 'Press to fire', 'ready'])
}
assert.strictEqual(describe(tank({ charges: 0, status: 'ready' })).hint, 'Hold to boost')
assert.strictEqual(describe(tank({ status: 'boosting' })).key, '')
{
  const three = extra => describe(tank(Object.assign({ charges: 3, status: 'ready', super: true, how: { drift: true, jump: true } }, extra)))
  assert.strictEqual(three({ cells: [1, 0, 0] }).hint, 'Press to fire one. Drift or jump to charge')
  assert.strictEqual(three({ cells: [1, 0.2, 0] }).hint, 'Press for one, double-tap for all')
  assert.strictEqual(three({ cells: [1, 1, 1], super: undefined }).hint, 'Press to fire one')
}
{
  const hot = extra => describe(Object.assign({ kind: 'overheat', cells: [0.8], danger: 0.667 }, extra))
  assert.deepStrictEqual([hot({ status: 'critical', timeLeft: 0.8 }).status, hot({ status: 'critical' }).critical], ['Let go! 0.8', true])
  assert.strictEqual(hot({ status: 'cooldown', timeLeft: 2 }).status, 'Wait 2.0')
  assert.strictEqual(hot({ status: 'broken' }).mood, 'bad')
}
assert.strictEqual(describe({ kind: 'nitrous', cells: [0.4], status: 'armed', key: 'btn_x' }).key, 'X')
assert.strictEqual(describe({ kind: 'nitrous', cells: [0], status: 'empty', key: 'btn_x' }).key, '')

assert.strictEqual(keyLabel('space', true), 'SPACE')
assert.strictEqual(keyLabel('button12', false), 'Button 12')
assert.strictEqual(keyLabel(undefined), '')

// clear of the chat, the powertrain buttons and the reset prompt
{
  const rect = (left, top, right, bottom) => ({ left, top, right, bottom })
  const wide = (...others) => placeAbove({ left: 760, right: 1160, height: 92 }, others, 1080)
  assert.strictEqual(wide(), 24)
  assert.strictEqual(wide(rect(180, 910, 730, 1080), rect(1430, 910, 1660, 1080)), 24, 'next to both on a 1080p screen')
  assert.strictEqual(wide(rect(740, 760, 1180, 890)), 24, 'the reset prompt is above it')
  assert.strictEqual(wide(rect(0, 0, 0, 0)), 24, 'hidden')
  const small = (...others) => placeAbove({ left: 440, right: 840, height: 92 }, others, 720)
  assert.strictEqual(small(rect(180, 550, 730, 720), rect(790, 550, 1020, 720)), 180, 'above both on a 720p screen')
  assert.strictEqual(small(rect(180, 550, 730, 720), rect(420, 480, 860, 530)), 250, 'and above the reset prompt')
  assert.strictEqual(small(rect(420, 100, 860, 710)), 24, 'not up in the view')
}

console.log('boostBar.js: all tests passed')
