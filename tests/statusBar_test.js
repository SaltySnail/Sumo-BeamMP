// Tests for Client/ui/modules/sumoStatusBar/sumoStatusBar.js. Run from the repository root:
//   node tests/statusBar_test.js
const assert = require('assert')
const { pickBar, formatTime, NewsQueue, zoneFraction, clearRight } = require('../Client/ui/modules/sumoStatusBar/sumoStatusBar.js')

const NOW = 100000
const round = extra => Object.assign({ visible: true, stage: 'round', running: true, ending: false, time: 48, roundLength: 300, endtime: -1, zoneLength: 30, zoneElapsed: 18 }, extra)
const idle = extra => Object.assign({ visible: true, stage: 'idle', running: false, time: 0 }, extra)
const pick = (state, status, stateAge = 0, statusAge = 0) => pickBar(state, NOW - stateAge, status, NOW - statusAge, NOW)

assert.strictEqual(formatTime(252), '4:12')
assert.strictEqual(formatTime(5), '0:05')
assert.strictEqual(formatTime(-3), '0:00')
assert.strictEqual(formatTime(3600), '60:00')

// a round, from countdown to clean-up
assert.deepStrictEqual(pick(round({ time: -40 })), { label: 'Loading cars', value: 'at most 0:40' })
assert.deepStrictEqual(pick(round({ time: -8 })), { label: 'Game starts in', value: '0:08' })
assert.deepStrictEqual(pick(round({ time: -4 })), { label: 'Game starts in', value: '0:04' })
for (const time of [-3, -2, -1]) assert.strictEqual(pick(round({ time })), null, 'the big 3-2-1 has the screen')
assert.deepStrictEqual(pick(round()), { label: 'Round', value: '4:12', pie: true })
assert.deepStrictEqual(pick(round({ time: 295 })), { label: 'Round', value: '0:05', pie: true, urgent: true })
assert.deepStrictEqual(pick(round({ ending: true, time: 50, endtime: 56 })), { label: 'Arena closes', value: '0:05' })
assert.strictEqual(pick(round({ zoneLength: undefined })).pie, false)

// waiting for cars: the game clock stands still then, so only the status is fresh
assert.deepStrictEqual(pick(round({ time: -20 }), { kind: 'waiting', names: ['Anna', 'Bob'], timeLeft: 48 }, 30000), { label: 'Waiting for', names: 'Anna, Bob', value: '0:48' })
assert.strictEqual(pick(round({ time: -20 }), { kind: 'waiting', names: ['A', 'B', 'C', 'D', 'E'], timeLeft: 1 }).names, 'A, B, C +2')
assert.strictEqual(pick(round({ time: -20 }), { kind: 'waiting', names: {}, timeLeft: 1 }).names, '') // empty Lua table
assert.strictEqual(pick(round(), { kind: 'waiting', names: ['A'], timeLeft: 1 }).label, 'Round')

// between rounds
assert.deepStrictEqual(pick(idle(), { kind: 'nextRound', timeLeft: 24 }), { label: 'Next round', value: '0:24' })
assert.deepStrictEqual(pick(null, { kind: 'nextRound', timeLeft: 24 }), { label: 'Next round', value: '0:24' })
assert.deepStrictEqual(pick(idle(), { kind: 'players', needed: 1 }), { label: 'Waiting for', value: '1 more player' })
assert.deepStrictEqual(pick(idle(), { kind: 'players', needed: 2 }), { label: 'Waiting for', value: '2 more players' })
assert.strictEqual(pick(idle(), null), null)

// hidden: the vote and vehicle screens have their own timer, alt+u, and when updates stop (left the server)
for (const stage of ['arenaVote', 'vehicleSelect']) assert.strictEqual(pick(idle({ stage }), { kind: 'nextRound', timeLeft: 9 }), null)
assert.strictEqual(pick(round({ visible: false })), null)
assert.strictEqual(pick(round(), null, 6000), null)
assert.strictEqual(pick(idle(), { kind: 'nextRound', timeLeft: 24 }, 0, 4000), null)

// safe zone pie keeps moving between updates and starts over with the next zone
assert.strictEqual(zoneFraction(round({ zoneElapsed: 15 }), 0), 0.5)
assert.strictEqual(zoneFraction(round({ zoneElapsed: 15 }), 7500), 0.75)
assert.ok(zoneFraction(round({ zoneElapsed: 29.5 }), 1000) < 0.05)

// the panel stays clear of what else is at the top right of a 1280px wide screen
{
  const box = { top: 52, bottom: 116, width: 132 }
  const rect = (left, top, right, bottom) => ({ left, top, right, bottom })
  const right = (...others) => clearRight(box, others, 1280, 458)
  assert.strictEqual(right(), 16)
  assert.strictEqual(right(rect(0, 0, 0, 0)), 16, 'hidden')
  assert.strictEqual(right(rect(1240, 0, 1280, 48)), 16, 'the closed key list is above it')
  assert.strictEqual(right(rect(1240, 0, 1280, 60)), 48)
  assert.strictEqual(right(rect(980, 30, 1280, 590)), 308, 'the player list')
  assert.strictEqual(right(rect(925, 0, 1280, 500), rect(860, 60, 1260, 700)), 428, 'the key list and the Sumo menu')
  assert.strictEqual(right(rect(0, 60, 470, 280)), 16, 'something at the left')
  assert.strictEqual(right(rect(500, 24, 1256, 88)), 458, 'not over the safe zone pie')
}

// news: one at a time, 4 seconds each, held behind a stage screen but never shown late
{
  const q = new NewsQueue()
  q.push('one', 0); q.push('one', 0); q.push('two', 0)
  assert.strictEqual(q.current(0, false), 'one')
  assert.strictEqual(q.current(3999, false), 'one')
  assert.strictEqual(q.current(4000, false), 'two')
  assert.strictEqual(q.current(8000, false), null)
  q.push('held', 10000)
  assert.strictEqual(q.current(11000, true), null)
  assert.strictEqual(q.current(12000, false), 'held')
  q.push('too late', 20000)
  assert.strictEqual(q.current(25000, true), null)
  assert.strictEqual(q.current(31000, false), null)
  q.push('', 40000)
  assert.strictEqual(q.current(40000, false), null)
}
console.log('statusBar_test: all passed')

// Layouts: players keep a saved copy of every layout, apps that no longer exist have to be in removedApps of the
// mod's layout file or that copy shows "Unknown app" boxes.
{
  const fs = require('fs')
  const path = require('path')
  const client = path.join(__dirname, '..', 'Client')
  const appsDir = path.join(client, 'ui/modules/apps')
  const apps = fs.readdirSync(appsDir).map(dir => JSON.parse(fs.readFileSync(path.join(appsDir, dir, 'app.json'), 'utf8')).directive)
  const layoutsDir = path.join(client, 'settings/ui_apps/originalLayouts/default')
  const readLayout = name => JSON.parse(fs.readFileSync(path.join(layoutsDir, name), 'utf8'))
  for (const file of fs.readdirSync(layoutsDir)) {
    for (const app of readLayout(file).apps) {
      if (app.appName.startsWith('sumo')) assert.ok(apps.includes(app.appName), file + ' uses the unknown app ' + app.appName)
    }
  }
  assert.ok(readLayout('sumo.uilayout.json').removedApps.sumotimer)
  assert.ok(readLayout('sumo.uilayout.json').removedApps.sumoprecountdown)
}
console.log('layouts: all passed')

// Loading: the JS that Sumo.lua runs in the UI. The UI page stays when the mod is updated, so an older bar has to go.
{
  const fs = require('fs')
  const path = require('path')
  const lua = fs.readFileSync(path.join(__dirname, '..', 'Client/lua/ge/extensions/Sumo.lua'), 'utf8')
  const template = lua.match(/be:queueJS\(string\.format\(\[\[(\(function\(\)\{[\s\S]*?\}\)\(\))\]\], path/)[1]
  const page = () => {
    const w = { scripts: [], calls: [] }
    w.document = { createElement: () => ({}), head: { appendChild: script => w.scripts.push(script) } }
    w.call = (version, method, data) => {
      const values = ['/bar.js', version, method, JSON.stringify(data)]
      new Function('window', 'document', template.replace(/%s/g, () => values.shift()))(w, w.document)
    }
    w.finish = name => { // the script has loaded: it makes a bar and takes over the queued calls
      const bar = { remove() { w.calls.push(name + ' removed'); delete w.sumoStatusBar }, state: data => w.calls.push(name + ' ' + data) }
      w.sumoStatusBar = bar
      const queue = w.sumoStatusBarQueue || []
      delete w.sumoStatusBarQueue
      queue.forEach(call => bar[call[0]](call[1]))
      w.scripts.shift().onload()
    }
    return w
  }
  const w = page()
  w.call('1', 'state', 'a'); w.call('1', 'state', 'b')
  assert.strictEqual(w.scripts.length, 1, 'loaded once')
  assert.strictEqual(w.scripts[0].src, '/bar.js?v=1')
  w.finish('v1'); w.call('1', 'state', 'c')
  assert.deepStrictEqual(w.calls, ['v1 a', 'v1 b', 'v1 c'])
  w.calls.length = 0
  w.call('2', 'state', 'd'); w.call('2', 'state', 'e')
  assert.strictEqual(w.scripts[0].src, '/bar.js?v=2')
  w.finish('v2'); w.call('2', 'state', 'f')
  assert.deepStrictEqual(w.calls, ['v1 removed', 'v2 d', 'v2 e', 'v2 f'])

  const old = page() // the first releases had no version at all
  old.sumoStatusBar = { remove() { old.calls.push('old removed'); delete old.sumoStatusBar }, state() { assert.fail('talked to the old bar') } }
  old.call('3', 'state', 'g')
  assert.deepStrictEqual(old.calls, ['old removed'])

  const failing = page()
  failing.call('1', 'state', 'a'); failing.scripts.shift().onerror()
  assert.strictEqual(failing.scripts[0].src, '/bar.js', 'without the version when that does not load')
  failing.scripts.shift().onerror(); failing.call('1', 'state', 'b')
  assert.strictEqual(failing.scripts.length, 1, 'tries again later')
}
console.log('loading: all passed')
