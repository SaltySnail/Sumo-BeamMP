// Tests for Client/ui/modules/sumoBoostPrompt/sumoBoostPrompt.js. Run from the repository root:
//   node tests/boostPrompt_test.js
const assert = require('assert')
const { ButtonListener, buttonLabel, texts } = require('../Client/ui/modules/sumoBoostPrompt/sumoBoostPrompt.js')

const listen = (...events) => {
  const listener = new ButtonListener('xinput0')
  return events.map(([control, value, controlType = 'button', devName = 'xinput0']) => listener.feed({ devName, control, value, controlType })).filter(Boolean)
}
assert.deepStrictEqual(listen(['btn_x', 1]), [], 'waits for the release, so the button does nothing in the game')
assert.deepStrictEqual(listen(['btn_x', 1], ['btn_x', 0]), ['btn_x'])
assert.deepStrictEqual(listen(['upov', 1, 'pov'], ['upov', 0, 'pov']), ['upov'])
assert.deepStrictEqual(listen(['btn_x', 0]), [], 'a button that was already held')
assert.deepStrictEqual(listen(['triggerr', 1, 'axis'], ['triggerr', 0, 'axis']), [], 'no axes')
assert.deepStrictEqual(listen(['button3', 1, 'button', 'wheel0'], ['button3', 0, 'button', 'wheel0']), [], 'another device')
assert.deepStrictEqual(listen(['btn_l', 1], ['btn_l btn_x', 1], ['btn_l btn_x', 0]), ['btn_x'], 'held with a modifier')
assert.deepStrictEqual(listen(['escape', 1, 'key', 'keyboard0'], ['escape', 0, 'key', 'keyboard0']), ['cancel'])
assert.deepStrictEqual(listen(['a', 1, 'key', 'keyboard0'], ['a', 0, 'key', 'keyboard0']), [])
assert.deepStrictEqual(new ButtonListener('xinput0').feed(undefined), null)

assert.strictEqual(buttonLabel('btn_a'), 'A')
assert.strictEqual(buttonLabel('btn_rt'), 'Right stick press')
assert.strictEqual(buttonLabel('upov'), 'D-pad up')
assert.strictEqual(buttonLabel('button12'), 'Button 12')
assert.strictEqual(buttonLabel('weird_thing'), 'weird_thing')

assert.ok(texts({ state: 'ask', deviceName: 'Pad' }).sub.includes('Pad'))
assert.strictEqual(texts({ state: 'taken', control: 'btn_x', takenBy: ['Shift down', 'Horn'] }).sub, 'X is also Shift down, Horn.')
assert.deepStrictEqual(texts({ state: 'taken', control: 'btn_x', takenBy: [] }).buttons.map(b => b[0]), ['use', 'pick', 'later'])
assert.strictEqual(texts({ state: 'done', control: 'btn_y' }).title, '✔ Boost is on Y')
assert.strictEqual(texts({ state: 'hidden' }), null)
console.log('boostPrompt UI tests passed')
