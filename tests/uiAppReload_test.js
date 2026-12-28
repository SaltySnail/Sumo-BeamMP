// Every UI app has to register its directive in the 'beamng.apps' module. After a rejoin the game loads the apps it
// had loaded before again, and only looks in that module for them (ui/modules/apps/app-service.js of the game,
// _loadAndCaptureDirectiveRegistrations). An app in another module opens once, but never again after a rejoin.
// Run: node tests/uiAppReload_test.js
const fs = require('fs'), path = require('path'), vm = require('vm'), assert = require('assert')

const APPS = path.join(__dirname, '../Client/ui/modules/apps')
let count = 0
for (const app of fs.readdirSync(APPS)) {
  const file = path.join(APPS, app, 'app.js')
  if (!fs.existsSync(file)) continue
  const modules = {}
  const angular = {
    module(name) {
      modules[name] = modules[name] || { found: [], directive(directive) { this.found.push(directive); return this } }
      return modules[name]
    },
  }
  vm.runInNewContext(fs.readFileSync(file, 'utf8'), { angular, window: {}, document: {}, console })
  const { directive } = JSON.parse(fs.readFileSync(path.join(APPS, app, 'app.json'), 'utf8'))
  const found = modules['beamng.apps'] ? modules['beamng.apps'].found : []
  assert(found.map(n => n.toLowerCase()).includes(directive.toLowerCase().replace(/-/g, '')),
    `${app}: ${directive} is not registered in beamng.apps, but in ${Object.keys(modules)}`)
  count++
}
assert(count > 0, 'no apps found')
console.log(`ok, ${count} apps can be loaded again after a rejoin`)
