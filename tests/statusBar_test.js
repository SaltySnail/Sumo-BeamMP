// Tests for Client/ui/modules/sumoStatusBar/sumoStatusBar.js. Run from the repository root:
//   node tests/statusBar_test.js
const assert = require('assert')
const { pickBar, formatTime, NewsQueue, zoneFraction, zoneSecondsLeft } = require('../Client/ui/modules/sumoStatusBar/sumoStatusBar.js')

const NOW = 100000
const round = extra => Object.assign({ visible: true, stage: 'round', running: true, ending: false, time: 48, roundLength: 300, endtime: -1, zoneLength: 30, zoneElapsed: 18 }, extra)
const idle = extra => Object.assign({ visible: true, stage: 'idle', running: false, time: 0 }, extra)
const pick = (state, status, stateAge = 0, statusAge = 0) => pickBar(state, NOW - stateAge, status, NOW - statusAge, NOW)

assert.strictEqual(formatTime(252), '4:12')
assert.strictEqual(formatTime(5), '0:05')
assert.strictEqual(formatTime(-3), '0:00')
assert.strictEqual(formatTime(3600), '60:00')

// a round, from countdown to clean-up
assert.deepStrictEqual(pick(round({ time: -8 })), { label: 'Game starts in', value: '0:08' })
assert.deepStrictEqual(pick(round({ time: -4 })), { label: 'Game starts in', value: '0:04' })
for (const time of [-3, -2, -1]) assert.strictEqual(pick(round({ time })), null, 'the big 3-2-1 has the screen')
assert.deepStrictEqual(pick(round()), { label: 'Round', value: '4:12', ring: true })
assert.deepStrictEqual(pick(round({ time: 295 })), { label: 'Round', value: '0:05', ring: true, urgent: true })
assert.deepStrictEqual(pick(round({ ending: true, time: 50, endtime: 56 })), { label: 'Arena closes', value: '0:05' })
assert.strictEqual(pick(round({ zoneLength: undefined })).ring, false)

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

// safe zone ring keeps moving between updates and starts over with the next zone
assert.strictEqual(zoneFraction(round({ zoneElapsed: 15 }), 0), 0.5)
assert.strictEqual(zoneFraction(round({ zoneElapsed: 15 }), 7500), 0.75)
assert.ok(zoneFraction(round({ zoneElapsed: 29.5 }), 1000) < 0.05)
assert.strictEqual(zoneSecondsLeft(round({ zoneElapsed: 0 }), 0), 30)
assert.strictEqual(zoneSecondsLeft(round({ zoneElapsed: 18 }), 0), 12)
assert.strictEqual(zoneSecondsLeft(round({ zoneElapsed: 29.5 }), 0), 1)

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
  assert.ok(readLayout('sumo_menu.uilayout.json').removedApps.sumoprecountdown)
}
console.log('layouts: all passed')
