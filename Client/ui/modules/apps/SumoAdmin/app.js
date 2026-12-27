angular.module('beamng.stuff')
.directive('sumoadmin', ['$interval', '$timeout', function ($interval, $timeout) {
  return {
    template: `
      <div class="sa-root">
        <style>
          /* Same look as the ctrl+s Sumo menu (SumoMenu/app.js): dark panel, orange accent, square controls. */
          .sa-root { box-sizing:border-box; width:100%; height:100%; display:flex; flex-direction:column; pointer-events:auto;
            font-family:Roboto, sans-serif; color:#fff; font-size:13px;
            background:linear-gradient(180deg, rgba(8,10,14,0.94), rgba(8,10,14,0.82)); border-top:4px solid #f5a623; }
          .sa-root * { box-sizing:border-box; }
          .sa-head { display:flex; align-items:flex-start; padding:16px 18px 10px; }
          .sa-kicker { font-size:12px; letter-spacing:3px; text-transform:uppercase; color:#f5a623; font-weight:700; }
          .sa-title { font-size:28px; font-weight:900; text-transform:uppercase; letter-spacing:1px; line-height:1.1; }
          .sa-x { margin-left:auto; background:rgba(255,255,255,0.08); border:none; color:#fff; font-size:16px; width:32px; height:32px; cursor:pointer; }
          .sa-x:hover { background:rgba(255,255,255,0.22); }
          .sa-body { flex:1 1 auto; overflow-y:auto; padding:0 18px 14px; }

          .sa-tabs { display:flex; margin:0 -18px 14px; padding:0 18px; border-bottom:1px solid rgba(255,255,255,0.1);
            position:sticky; top:0; z-index:20; background:rgba(8,10,14,0.96); }
          .sa-tab { flex:1; padding:10px 4px 8px; border:none; border-bottom:3px solid transparent; background:none; color:rgba(255,255,255,0.6);
            cursor:pointer; font-size:12px; font-weight:700; letter-spacing:0.5px; text-transform:uppercase; white-space:nowrap; }
          .sa-tab:hover { color:#fff; }
          .sa-tab.on { color:#fff; border-bottom-color:#f5a623; }

          .sa-sec { margin-bottom:16px; }
          .sa-sec h4 { margin:0 0 6px 0; font-size:12px; letter-spacing:3px; text-transform:uppercase; color:#f5a623; font-weight:700; }
          .sa-row { display:flex; gap:6px; align-items:center; margin-bottom:6px; }
          .sa-row:last-child { margin-bottom:0; }

          .sa-btn { flex:1; padding:8px 10px; border:none; background:rgba(255,255,255,0.12); color:#fff; cursor:pointer; font-size:12px; }
          .sa-btn:hover:not([disabled]) { background:rgba(255,255,255,0.25); }
          .sa-btn[disabled] { opacity:0.35; cursor:default; }
          .sa-btn.main { background:#f5a623; color:#111; font-weight:800; text-transform:uppercase; letter-spacing:1px; }
          .sa-btn.main:hover:not([disabled]) { background:#ffb940; }
          .sa-btn.go { background:#4cd964; color:#111; font-weight:800; text-transform:uppercase; letter-spacing:1px; }
          .sa-btn.go:hover:not([disabled]) { background:#6be27f; }
          .sa-btn.stop { background:rgba(255,77,77,0.85); font-weight:700; }
          .sa-btn.stop:hover:not([disabled]) { background:#ff4d4d; }

          .sa-in { flex:1; padding:8px; border:none; border-bottom:2px solid rgba(255,255,255,0.2); background:rgba(0,0,0,0.35); color:#fff; font-size:12px; min-width:0; }
          .sa-in:focus { outline:none; border-bottom-color:#f5a623; }
          .sa-num { flex:0 0 64px; }

          /* checkboxes become the menu's switches; the checkboxes in lists stay small square ticks */
          .sa-root input[type=checkbox] { -webkit-appearance:none; appearance:none; margin:0; cursor:pointer; position:relative; flex:0 0 auto; }
          .sa-check { display:flex; align-items:center; gap:12px; padding:9px 12px; background:rgba(255,255,255,0.06); cursor:pointer; margin-bottom:6px; }
          .sa-check:hover { background:rgba(255,255,255,0.1); }
          .sa-check input[type=checkbox] { order:2; margin-left:auto; width:40px; height:22px; border-radius:11px; background:rgba(255,255,255,0.2); transition:background 0.15s; }
          .sa-check input[type=checkbox]:after { content:''; position:absolute; top:3px; left:3px; width:16px; height:16px; border-radius:50%; background:#fff; transition:left 0.15s; }
          .sa-check input[type=checkbox]:checked { background:#f5a623; }
          .sa-check input[type=checkbox]:checked:after { left:21px; }
          .sa-item input[type=checkbox] { width:14px; height:14px; margin:0 8px 0 0; vertical-align:middle; border:2px solid rgba(255,255,255,0.45); }
          .sa-item input[type=checkbox]:checked { background:#f5a623; border-color:#f5a623; }
          .sa-item input[type=checkbox]:checked:after { content:''; position:absolute; left:3px; top:0; width:4px; height:7px; border:solid #111; border-width:0 2px 2px 0; transform:rotate(45deg); }

          .sa-muted { color:rgba(255,255,255,0.6); font-size:12px; }
          .sa-warn { font-size:12px; margin-top:6px; padding:6px 10px; background:rgba(245,166,35,0.14); border-left:3px solid #f5a623; }
          .sa-ok { color:#4cd964; } .sa-bad { color:#ff4d4d; }

          .sa-list { max-height:160px; overflow-y:auto; background:rgba(0,0,0,0.3); }
          .sa-item { display:flex; justify-content:space-between; align-items:center; padding:7px 10px; cursor:pointer; border-bottom:1px solid rgba(255,255,255,0.06); }
          .sa-item:last-child { border-bottom:none; }
          .sa-item:hover { background:rgba(255,255,255,0.08); }
          .sa-item.sel { background:rgba(245,166,35,0.2); box-shadow:inset 3px 0 0 #f5a623; }
          .sa-item.off > span:first-child { color:rgba(255,255,255,0.45); }
          .sa-item .sa-btn { padding:5px 10px; text-transform:none; letter-spacing:0; }

          .sa-thumb { flex:0 0 auto; width:64px; height:36px; background:rgba(0,0,0,0.35) center/cover no-repeat; }
          .sa-thumb.small { width:36px; height:20px; }
          .sa-thumbs { display:flex; gap:3px; margin:0 10px 0 auto; }

          .sa-dd { position:relative; flex:1; min-width:0; }
          .sa-dd-btn { width:100%; text-align:left; padding:8px 26px 8px 10px; border:none; background:rgba(255,255,255,0.1); color:#fff; font-size:12px; cursor:pointer; position:relative; }
          .sa-dd-btn:hover { background:rgba(255,255,255,0.18); }
          .sa-dd-btn:after { content:'\\25BE'; position:absolute; right:10px; top:7px; color:#f5a623; }
          .sa-dd-list { position:absolute; left:0; right:0; top:100%; z-index:30; max-height:220px; overflow-y:auto; background:#14171d; border-top:2px solid #f5a623; box-shadow:0 8px 20px rgba(0,0,0,0.5); }
          .sa-dd-item { padding:8px 10px; cursor:pointer; }
          .sa-dd-item:hover { background:rgba(255,255,255,0.1); }
          .sa-dd-item.sel { background:rgba(245,166,35,0.2); }

          .sa-tag { font-size:10px; font-weight:700; letter-spacing:1px; text-transform:uppercase; background:#f5a623; color:#111; padding:1px 5px; margin-left:6px; }
          .sa-key { font-size:11px; color:rgba(255,255,255,0.45); margin-left:6px; }
          .sa-tag.off { background:rgba(255,255,255,0.2); color:#fff; }
        </style>

        <div class="sa-head">
          <div>
            <div class="sa-kicker">Sumo</div>
            <div class="sa-title">Admin</div>
          </div>
          <button class="sa-x" ng-click="close()" title="Close (ctrl+shift+s)">&#x2715;</button>
        </div>

        <div class="sa-body">

        <div ng-if="!local.admin" class="sa-sec">
          You are not an admin. Type <b>/sumo admin &lt;password&gt;</b> in chat to become one.
        </div>

        <div ng-if="local.admin">
          <div class="sa-tabs">
            <button class="sa-tab" ng-class="{on: ui.tab === 'game'}" ng-click="ui.tab = 'game'">Game</button>
            <button class="sa-tab" ng-class="{on: ui.tab === 'arenas'}" ng-click="ui.tab = 'arenas'">Arena editor</button>
            <button class="sa-tab" ng-class="{on: ui.tab === 'classes'}" ng-click="ui.tab = 'classes'">Classes</button>
            <button class="sa-tab" ng-class="{on: ui.tab === 'scores'}" ng-click="openScores()">Scores</button>
            <button class="sa-tab" ng-class="{on: ui.tab === 'settings'}" ng-click="ui.tab = 'settings'">Settings</button>
            <button class="sa-tab" ng-class="{on: ui.tab === 'tests'}" ng-click="ui.tab = 'tests'">Tests</button>
          </div>

          <!-- ============ GAME ============ -->
          <div ng-if="ui.tab === 'game'">
            <div class="sa-sec">
              <h4>Round</h4>
              <div class="sa-row sa-muted">
                Arena: <b style="color:#fff">{{ server.arena ? arenaTitle(server.arena) : '-' }}</b> &middot;
                Next round: <b style="color:#fff">{{ server.fixedArena ? arenaTitle(server.fixedArena) : 'random' }}</b> &middot;
                <span ng-class="server.gameRunning ? 'sa-ok' : 'sa-muted'">{{ server.gameRunning ? 'Game running' : 'No game running' }}</span>
              </div>
              <div class="sa-row">
                <input class="sa-in sa-num" type="number" min="1" max="60" ng-model="form.minutes" />
                <span class="sa-muted">minutes</span>
                <button class="sa-btn go" ng-disabled="server.gameRunning" ng-click="startGame()">Start</button>
                <button class="sa-btn stop" ng-disabled="!server.gameRunning" ng-click="cmd('stop')">Stop</button>
              </div>
              <div class="sa-muted">Needs {{ server.playersNeededForGame || 2 }} players or more.</div>
            </div>

            <div class="sa-sec">
              <h4>Arena</h4>
              <div class="sa-row">
                <div class="sa-dd">
                  <button class="sa-dd-btn" ng-click="ui.dd = !ui.dd">{{ form.arena ? arenaTitle(form.arena) : 'Random arena each round' }}</button>
                  <div class="sa-dd-list" ng-if="ui.dd">
                    <div class="sa-dd-item" ng-class="{sel: !form.arena}" ng-click="form.arena = ''; ui.dd = false">Random arena each round</div>
                    <div class="sa-dd-item" ng-repeat="a in serverArenas()" ng-class="{sel: a === form.arena}" ng-click="form.arena = a; ui.dd = false">{{ arenaTitle(a) }}<span class="sa-key" ng-if="arenaTitle(a) !== a">{{ a }}</span><span class="sa-tag off" ng-if="arenaDisabled(a)">disabled</span></div>
                    <div class="sa-dd-item sa-muted" ng-if="!serverArenas().length">No arenas</div>
                  </div>
                </div>
                <button class="sa-btn main" ng-click="cmd('arena ' + (form.arena || 'random'))">{{ form.arena ? 'Play this arena' : 'Play random arenas' }}</button>
              </div>
              <div class="sa-row">
                <button class="sa-btn" ng-click="cmd('show arena')">Show arena</button>
                <button class="sa-btn" ng-disabled="!form.arena" ng-click="editArena(form.arena)">Show with goals &amp; spawns</button>
                <button class="sa-btn" ng-click="hide()">Hide</button>
              </div>
            </div>

            <div class="sa-sec">
              <h4>Arenas in rotation</h4>
              <div class="sa-list">
                <div class="sa-item" ng-repeat="a in serverArenas()" ng-class="{off: arenaDisabled(a)}" ng-click="toggleArena(a)">
                  <span><input type="checkbox" ng-checked="!arenaDisabled(a)" />{{ arenaTitle(a) }}<span class="sa-key" ng-if="arenaTitle(a) !== a">{{ a }}</span><span class="sa-tag" ng-if="a === server.arena">current</span></span>
                  <span class="sa-muted">{{ arenaDisabled(a) ? 'disabled' : '' }}</span>
                </div>
                <div class="sa-item sa-muted" ng-if="!serverArenas().length">No arenas</div>
              </div>
              <div class="sa-row" style="margin-top:6px;">
                <button class="sa-btn" ng-disabled="!toList(server.disabledArenas).length" ng-click="enableAllArenas()">Enable all</button>
              </div>
              <div class="sa-muted">Unchecked arenas are skipped by random arena picks and arena votes. You can still play them with "Play this arena".</div>
              <div class="sa-warn" ng-if="serverArenas().length && enabledArenaCount() === 0">Every arena is disabled, so random picks use all of them.</div>
              <div class="sa-warn" ng-if="enabledArenaCount() === 1">Only one arena is enabled, so there is no arena vote.</div>
            </div>

            <div class="sa-sec">
              <h4>Quick toggles</h4>
              <div class="sa-muted" style="margin-bottom:6px;">Not saved: they last until the server restarts or settings.json changes. Save them in the Settings tab to keep them.</div>
              <label class="sa-check"><input type="checkbox" ng-model="server.teams" ng-change="cmd('teams ' + server.teams)" /> Teams</label>
              <label class="sa-check"><input type="checkbox" ng-model="server.randomVehicles" ng-change="cmd('random vehicles ' + server.randomVehicles)" /> Random vehicles</label>
              <label class="sa-check"><input type="checkbox" ng-model="server.autoStart" ng-change="cmd('auto ' + server.autoStart)" /> Auto start rounds</label>
              <label class="sa-check" title="Gold, silver and bronze crowns on the cars of the 3 highest total scores. Can be turned off per class in the Classes tab."><input type="checkbox" ng-model="server.crowns" ng-change="cmd('crowns ' + server.crowns)" /> Crowns for the top 3</label>
            </div>
          </div>

          <!-- ============ SCORES ============ -->
          <div ng-if="ui.tab === 'scores'">
            <div class="sa-sec">
              <h4>Total scores</h4>
              <div class="sa-muted" style="margin-bottom:6px;">Everyone with a saved score, also players who are not on the server.</div>
              <div class="sa-row" ng-if="scores">
                <button class="sa-btn" ng-class="scoresLocked ? 'main' : 'stop'" ng-click="cmd(scoresLocked ? 'scores unlock' : 'scores lock')">{{ scoresLocked ? 'Unlock scores' : 'Lock scores' }}</button>
              </div>
              <div class="sa-warn" ng-if="scoresLocked">Scores are locked. Rounds are still played, but don't change the totals.</div>
              <div class="sa-muted" style="margin-bottom:6px;" ng-if="scores && !scoresLocked">Lock the scores when the event is over. A round that is being played won't count anymore.</div>
              <div class="sa-list" style="max-height:none;">
                <div class="sa-item" style="cursor:default;" ng-repeat="p in scores track by p.name">
                  <span><span class="sa-muted" style="display:inline-block; min-width:30px;">{{ $index + 1 }}.</span>{{ p.name }}<span class="sa-tag" ng-if="p.online">online</span></span>
                  <b>{{ p.score }}</b>
                </div>
                <div class="sa-item sa-muted" style="cursor:default;" ng-if="!scores.length">{{ scores ? 'No scores saved yet.' : 'Loading scores...' }}</div>
              </div>
            </div>
          </div>

          <!-- ============ SETTINGS ============ -->
          <div ng-if="ui.tab === 'settings'">
            <div class="sa-sec">
              <h4>Rounds</h4>
              <label class="sa-check" ng-repeat="b in settingChecks.rounds"><input type="checkbox" ng-model="settings[b.key]" ng-change="touch()" /> {{ b.label }}<span class="sa-tag" ng-if="fromEnv(b.key)">env</span></label>
              <div class="sa-row" ng-repeat="n in settingNumbers">
                <input class="sa-in sa-num" type="number" min="{{ n.min }}" max="{{ n.max }}" ng-model="settings[n.key]" ng-change="touch()" />
                <span class="sa-muted">{{ n.label }}</span><span class="sa-tag" ng-if="fromEnv(n.key)">env</span>
              </div>
            </div>

            <div class="sa-sec">
              <h4>Server</h4>
              <label class="sa-check" ng-repeat="b in settingChecks.server"><input type="checkbox" ng-model="settings[b.key]" ng-change="touch()" /> {{ b.label }}<span class="sa-tag" ng-if="fromEnv(b.key)">env</span></label>
            </div>

            <div class="sa-sec">
              <h4>Admins</h4>
              <div class="sa-list" style="margin-bottom:6px;">
                <div class="sa-item" ng-repeat="name in settings.admins track by $index" style="cursor:default; align-items:center;">
                  <span>{{ name }}<span class="sa-tag" ng-if="name === server.myName">you</span></span>
                  <button class="sa-btn stop" style="flex:none;" ng-click="removeAdmin($index)">Remove</button>
                </div>
                <div class="sa-item sa-muted" ng-if="!settings.admins.length">No admins: {{ settings.adminPassword ? 'only players that know the password are admins.' : 'everyone that may use chat commands is an admin.' }}</div>
              </div>
              <div class="sa-row">
                <div class="sa-dd">
                  <button class="sa-dd-btn" ng-click="ui.ddPlayer = !ui.ddPlayer">Add a player on the server</button>
                  <div class="sa-dd-list" ng-if="ui.ddPlayer">
                    <div class="sa-dd-item" ng-repeat="p in playersNotAdmin()" ng-click="addAdmin(p); ui.ddPlayer = false">{{ p }}</div>
                    <div class="sa-dd-item sa-muted" ng-if="!playersNotAdmin().length" ng-click="ui.ddPlayer = false">Everyone here is an admin</div>
                  </div>
                </div>
              </div>
              <div class="sa-row">
                <input class="sa-in" placeholder="Player name (exactly as in BeamMP)" ng-model="form.newAdmin" />
                <button class="sa-btn" ng-disabled="!form.newAdmin.trim()" ng-click="addAdmin(form.newAdmin); form.newAdmin = ''">Add</button>
              </div>
              <div class="sa-row">
                <input class="sa-in" ng-if="ui.showPassword" type="text" placeholder="No admin password" ng-model="settings.adminPassword" ng-change="touch()" />
                <input class="sa-in" ng-if="!ui.showPassword" type="password" placeholder="No admin password" ng-model="settings.adminPassword" ng-change="touch()" />
                <button class="sa-btn" style="flex:none;" ng-click="ui.showPassword = !ui.showPassword">{{ ui.showPassword ? 'Hide' : 'Show' }}</button>
              </div>
              <div class="sa-muted">Players that know the password become admin with <b>/sumo admin &lt;password&gt;</b> until the server restarts.<span class="sa-tag" ng-if="fromEnv('adminPassword')">env</span></div>
            </div>

            <div class="sa-sec">
              <div class="sa-row">
                <button class="sa-btn main" ng-disabled="!ui.settingsDirty" ng-click="saveSettings()">Save settings</button>
                <button class="sa-btn" ng-disabled="!ui.settingsDirty" ng-click="revertSettings()">Undo changes</button>
              </div>
              <div class="sa-muted">Saving writes the server's settings.json and applies right away, for everyone.
                Editing settings.json, allowedConfigs.json or arenas.json on the server by hand also applies within a few seconds.</div>
              <div class="sa-warn" ng-if="anyFromEnv()">Settings marked <span class="sa-tag" style="margin-left:0">env</span> are set by an environment variable of the server, which wins over settings.json.</div>
            </div>
          </div>

          <!-- ============ TESTS ============ -->
          <!-- the tests themselves are in Server/Sumo/SumoTests.lua, new ones show up here by themselves -->
          <div ng-if="ui.tab === 'tests'">
            <div class="sa-sec">
              <h4>What to test</h4>
              <div class="sa-row">
                <div class="sa-dd">
                  <button class="sa-dd-btn" ng-click="ui.ddTestArena = !ui.ddTestArena; ui.ddTestClass = false">{{ form.testArena ? arenaTitle(form.testArena) : 'All arenas' }}</button>
                  <div class="sa-dd-list" ng-if="ui.ddTestArena">
                    <div class="sa-dd-item" ng-class="{sel: !form.testArena}" ng-click="form.testArena = ''; ui.ddTestArena = false">All arenas</div>
                    <div class="sa-dd-item" ng-repeat="a in serverArenas()" ng-class="{sel: a === form.testArena}" ng-click="form.testArena = a; ui.ddTestArena = false">{{ arenaTitle(a) }}<span class="sa-key" ng-if="arenaTitle(a) !== a">{{ a }}</span></div>
                  </div>
                </div>
                <div class="sa-dd">
                  <button class="sa-dd-btn" ng-click="ui.ddTestClass = !ui.ddTestClass; ui.ddTestArena = false">{{ form.testClass || 'All classes' }}</button>
                  <div class="sa-dd-list" ng-if="ui.ddTestClass">
                    <div class="sa-dd-item" ng-class="{sel: !form.testClass}" ng-click="form.testClass = ''; ui.ddTestClass = false">All classes</div>
                    <div class="sa-dd-item" ng-repeat="c in classNames()" ng-class="{sel: c === form.testClass}" ng-click="form.testClass = c; ui.ddTestClass = false">{{ c }}</div>
                  </div>
                </div>
              </div>
              <div class="sa-row">
                <input class="sa-in sa-num" type="number" min="1" max="600" ng-model="form.testWait" />
                <span class="sa-muted">seconds each car stands on its spawn</span>
              </div>
            </div>

            <div class="sa-sec">
              <h4>Tests</h4>
              <div class="sa-list" style="max-height:none; margin-bottom:6px;">
                <div class="sa-item" style="cursor:default;" ng-repeat="t in toList(tests.tests) track by t.id">
                  <span>{{ t.name }}
                    <div class="sa-muted">{{ t.description }}</div>
                    <div class="sa-muted" ng-if="t.perCarAndArena">{{ testEstimate() }}</div>
                  </span>
                  <button class="sa-btn" style="flex:none; margin-left:10px;" ng-disabled="!canRunTests()" ng-click="runTests([t.id])">Run</button>
                </div>
                <div class="sa-item sa-muted" ng-if="!toList(tests.tests).length">No tests received from the server yet.</div>
              </div>
              <div class="sa-row">
                <button class="sa-btn main" ng-disabled="!canRunTests()" ng-click="runTests()">Run all</button>
                <button class="sa-btn stop" ng-disabled="!tests.running" ng-click="testAction({ action: 'stop' })">Stop</button>
              </div>
              <div class="sa-muted">Test cars are yours, the other players keep their cars. No rounds start while tests are running.</div>
              <div class="sa-warn" ng-if="editingArena()">You have an arena open for editing. Save it and press Hide arena in the Arena editor first, tests replace the arena that is shown.</div>
              <div class="sa-warn" ng-if="server.gameRunning">Wait until the round is over to run tests.</div>
            </div>

            <div class="sa-sec" ng-if="tests.hasRun">
              <h4>Results</h4>
              <div class="sa-row">
                <span ng-if="tests.running">Running: <b>{{ tests.test }}</b><span class="sa-muted" ng-if="tests.status"> &middot; {{ tests.status }}</span></span>
                <span ng-if="!tests.running">{{ tests.stopped ? 'Not finished, ' + tests.stopped : 'Done' }}</span>
              </div>
              <div class="sa-row"><span class="sa-ok">{{ tests.passed }} passed</span><span ng-class="tests.failed ? 'sa-bad' : 'sa-muted'">{{ tests.failed }} failed</span></div>
              <div class="sa-list" style="max-height:260px; margin-bottom:8px;" ng-if="tests.failed">
                <div class="sa-item" style="cursor:default;" ng-repeat="r in toList(tests.failures) track by $index">
                  <span><span class="sa-bad">FAIL</span> {{ r.name }}<div class="sa-muted">{{ r.problem }}</div></span>
                </div>
              </div>
              <div class="sa-muted" ng-if="tests.failed > toList(tests.failures).length">Showing the first {{ toList(tests.failures).length }} failures.</div>
              <div class="sa-muted" style="margin-bottom:4px;">Latest checks</div>
              <div class="sa-list">
                <div class="sa-item" style="cursor:default;" ng-repeat="r in toList(tests.recent) track by $index">
                  <span><span ng-class="r.ok ? 'sa-ok' : 'sa-bad'">{{ r.ok ? 'PASS' : 'FAIL' }}</span> {{ r.name }}</span>
                </div>
              </div>
              <div class="sa-muted" style="margin-top:6px;" ng-if="!tests.running">Every result is in testResults.json in the server's Data folder.</div>
            </div>
          </div>

          <!-- ============ CLASSES ============ -->
          <div ng-if="ui.tab === 'classes'">
            <div class="sa-sec">
              <h4>Round class</h4>
              <div class="sa-row">
                <div class="sa-dd">
                  <button class="sa-dd-btn" ng-click="ui.ddClass = !ui.ddClass">{{ server.fixedClass || 'Random class each round' }}</button>
                  <div class="sa-dd-list" ng-if="ui.ddClass">
                    <div class="sa-dd-item" ng-class="{sel: !server.fixedClass}" ng-click="setFixedClass('')">Random class each round</div>
                    <div class="sa-dd-item" ng-repeat="c in classNames()" ng-if="classCars(c).length && !classDisabled(c)" ng-class="{sel: c === server.fixedClass}" ng-click="setFixedClass(c)">{{ c }}</div>
                  </div>
                </div>
              </div>
              <div class="sa-muted" ng-if="server.lastClass">Last round used {{ server.lastClass }}.</div>
              <div class="sa-warn" ng-if="!server.randomVehicles">Random vehicles is off, so rounds use everyone's own car. Turn it on in the Game tab to play with classes.</div>
            </div>

            <div class="sa-sec">
              <h4>Classes</h4>
              <div class="sa-list">
                <div class="sa-item" ng-repeat="c in classNames()" ng-class="{sel: c === form.cls, off: classDisabled(c)}" ng-click="pickClass(c)">
                  <span><input type="checkbox" title="Use this class in random picks" ng-checked="!classDisabled(c)" ng-click="toggleClass(c); $event.stopPropagation()" />{{ c }}<span class="sa-tag" ng-if="c === server.fixedClass">every round</span><span class="sa-tag off" ng-if="classDisabled(c)">disabled</span></span>
                  <span class="sa-thumbs"><span class="sa-thumb small" ng-repeat="car in classCars(c) | limitTo:3" ng-if="carPictures[car.path]" ng-style="carThumb(car.path)"></span></span>
                  <span class="sa-muted">{{ classCars(c).length }} cars</span>
                </div>
                <div class="sa-item sa-muted" ng-if="!classNames().length">No classes yet.</div>
              </div>
              <div class="sa-row" style="margin-top:6px;">
                <input class="sa-in" placeholder="New class name" ng-model="form.newClass" />
                <button class="sa-btn" ng-disabled="!validClass(form.newClass) || classExists(form.newClass)" ng-click="createClass()">Create class</button>
              </div>
              <div class="sa-warn" ng-if="form.newClass && !validClass(form.newClass)">Use only letters, numbers, spaces, - and _ (40 at most).</div>
              <div class="sa-muted" style="margin-top:6px;">Unchecked classes are skipped when a round picks a random class.</div>
              <div class="sa-warn" ng-if="classNames().length && enabledClassCount() === 0">Every class with cars is disabled, so random picks use all of them.</div>
            </div>

            <div class="sa-sec">
              <h4>Car pictures</h4>
              <div class="sa-row" ng-if="!(pictureStatus.busy && pictureStatus.cars)">
                <button class="sa-btn main" ng-disabled="pictureStatus.busy || server.gameRunning || !pictureStatus.carsMissing" ng-click="picturesLua('takeMissingCars()')">{{ pictureStatus.carsMissing ? 'Take ' + pictureStatus.carsMissing + ' missing' : pictureStatus.carsKnown ? 'None missing' : 'Loading...' }}</button>
                <button class="sa-btn" ng-disabled="pictureStatus.busy || server.gameRunning || !allCars().length" ng-click="ui.confirmRetake = true">Retake all {{ allCars().length }}</button>
              </div>
              <div class="sa-warn" style="margin:0 0 6px;" ng-if="ui.confirmRetake && !pictureStatus.busy && !server.gameRunning">
                <div><b>Are you sure?</b> This takes a new picture of all {{ allCars().length }} cars and replaces the ones they have now.</div>
                <div class="sa-row" style="margin-top:6px;">
                  <button class="sa-btn stop" ng-click="retakeAllCars()">Yes, retake all {{ allCars().length }}</button>
                  <button class="sa-btn" ng-click="ui.confirmRetake = false">Cancel</button>
                </div>
              </div>
              <div class="sa-row" ng-if="pictureStatus.busy && pictureStatus.cars">
                <button class="sa-btn stop" ng-click="picturesLua('stopCars()')">Stop after this car</button>
              </div>
              <div class="sa-row sa-muted" ng-if="pictureStatus.text">{{ pictureStatus.text }}</div>
              <div class="sa-muted">Shown when players pick a vehicle. Your car changes into each class car for its picture, and changes back at the end.
                The UI disappears for a moment every time. "Retake all" gives every car the same look, a replaced picture is kept as .jpg.bak.</div>
            </div>

            <div class="sa-sec" ng-if="form.cls && classExists(form.cls)">
              <h4>{{ form.cls }}</h4>
              <div class="sa-list" style="margin-bottom:6px;">
                <div class="sa-item" ng-repeat="car in classCars(form.cls)" ng-class="{sel: car.path === local.myClassCar}" style="cursor:default; align-items:center;">
                  <span class="sa-thumb" style="margin-right:10px;" ng-style="carThumb(car.path)"></span>
                  <span style="flex:1;">{{ car.name }} <span class="sa-muted">&middot; {{ car.model }}</span><span class="sa-tag" ng-if="car.path === local.myClassCar">your car</span></span>
                  <span style="display:flex; gap:4px;">
                    <button class="sa-btn main" style="flex:none;" ng-if="car.path === local.myClassCar" ng-click="overwriteCar(car)">{{ ui.confirmOverwrite === car.path ? 'Really overwrite?' : 'Overwrite' }}</button>
                    <button class="sa-btn" style="flex:none;" ng-disabled="server.gameRunning" ng-click="classAction('preview', form.cls, car.path)">Try</button>
                    <button class="sa-btn" style="flex:none;" title="Take the picture of this car again" ng-disabled="pictureStatus.busy || server.gameRunning" ng-click="picturesLua('takeCar(' + luaStr(car.path) + ')')">Picture</button>
                    <button class="sa-btn stop" style="flex:none;" ng-click="classAction('removeCar', form.cls, car.path)">Remove</button>
                  </span>
                </div>
                <div class="sa-item sa-muted" ng-if="!classCars(form.cls).length">No cars yet, rounds skip this class until it has one.</div>
              </div>
              <label class="sa-check" style="margin-bottom:6px;"><input type="checkbox" ng-checked="classCrowns(form.cls)" ng-click="setClassCrowns(form.cls, !classCrowns(form.cls))" /> Crowns for the top 3 in this class</label>
              <div class="sa-warn" ng-if="!server.crowns">Crowns are off for every class in the Game tab.</div>
              <div class="sa-row sa-muted">Your car: <b style="color:#fff">&nbsp;{{ local.myCarModel ? local.myCarModel + ' (' + local.myCarConfig + ')' : 'none' }}</b></div>
              <div class="sa-row">
                <input class="sa-in" placeholder="Name for this car" ng-model="form.carName" ng-change="form.carNameEdited = true" />
                <button class="sa-btn main" ng-disabled="!local.myCarModel" ng-click="addMyCar()">Add my car</button>
              </div>
              <div class="sa-muted" style="margin-bottom:8px;">"Add my car" saves your car's parts, tuning and paint as a new .pc file on the server and adds it to this class.
                To change a car: "Try" it, change it in the vehicle config menu, then "Overwrite" saves it over the old one (in every class that has it, the old version is kept as .pc.bak).</div>
              <div class="sa-muted" ng-if="local.myClassCar && !isInClass(form.cls, local.myClassCar)" style="margin-bottom:8px;">
                You are driving <b>{{ local.myClassCar }}</b>, which is in another class: pick that class to overwrite it.</div>
              <div class="sa-row">
                <input class="sa-in" placeholder="New name" ng-model="form.renameTo" />
                <button class="sa-btn" ng-disabled="!validClass(form.renameTo) || classExists(form.renameTo)" ng-click="renameClass()">Rename</button>
                <button class="sa-btn" ng-click="toggleClass(form.cls)">{{ classDisabled(form.cls) ? 'Enable class' : 'Disable class' }}</button>
                <button class="sa-btn stop" ng-click="deleteClass()">{{ ui.confirmDelete === form.cls ? 'Really delete?' : 'Delete class' }}</button>
              </div>
            </div>
          </div>

          <!-- ============ ARENA EDITOR ============ -->
          <div ng-if="ui.tab === 'arenas'">
            <div class="sa-sec">
              <h4>1. Pick an arena</h4>
              <div class="sa-list">
                <div class="sa-item" ng-repeat="a in local.arenas" ng-class="{sel: a.name === form.editArena}" ng-click="pickArena(a.name)">
                  <span>{{ arenaTitle(a.name) }}<span class="sa-key" ng-if="arenaTitle(a.name) !== a.name">{{ a.name }}</span><span class="sa-tag" ng-if="a.name === server.arena">current</span><span class="sa-tag" ng-if="a.name === local.obstaclesArena">shown</span><span class="sa-tag off" ng-if="arenaDisabled(a.name)">disabled</span></span>
                  <span class="sa-muted">{{ a.goals }} goals &middot; {{ a.spawns }} spawns &middot; {{ a.safezoneTime }}s</span>
                </div>
                <div class="sa-item sa-muted" ng-if="!local.arenas.length">No arenas received from the server yet.</div>
              </div>
              <div class="sa-row" style="margin-top:6px;">
                <input class="sa-in" placeholder="Arena name, or a new one" ng-model="form.editArena" />
                <button class="sa-btn" ng-disabled="!isExisting(form.editArena)" ng-click="editArena(form.editArena)">Show for editing</button>
              </div>
              <div class="sa-warn" ng-if="form.editArena && !validName(form.editArena)">Use only letters, numbers, - and _.</div>
              <div class="sa-muted" ng-if="validName(form.editArena) && !isExisting(form.editArena)">
                <b>{{ form.editArena }}</b> is a new arena: build its obstacles in the SumoObstacles group and add its goals and spawns below.
              </div>
              <div class="sa-row" style="margin-top:6px;" ng-if="isExisting(form.editArena)">
                <span style="flex:0 0 70px;">Name</span>
                <input class="sa-in" maxlength="40" placeholder="{{ splitKey(form.editArena) }}" ng-model="form.arenaTitle" ng-change="ui.arenaTitleEdited = true" />
                <button class="sa-btn main" ng-click="saveArenaTitle()">Save name</button>
              </div>
              <div class="sa-muted" ng-if="isExisting(form.editArena)">The name players see in the vote, the menus and chat. Empty shows {{ splitKey(form.editArena) }}. The arena itself stays {{ form.editArena }}.</div>
            </div>

            <div class="sa-sec">
              <h4>2. Obstacles</h4>
              <div class="sa-row sa-muted" ng-if="local.obstaclesArena">
                Showing <b style="color:#fff">&nbsp;{{ local.obstaclesArena }}&nbsp;</b> &middot;
                <span ng-class="local.obstaclesUnpacked ? 'sa-ok' : 'sa-bad'">&nbsp;{{ local.obstaclesUnpacked ? 'unpacked' + (local.obstaclesUnpackedInto ? ' into ' + local.obstaclesUnpackedInto : '') + ', ready to save' : 'not unpacked yet' }}</span>
              </div>
              <div class="sa-row sa-muted" ng-if="!local.obstaclesArena">
                <span ng-class="local.newObstacleGroup ? 'sa-ok' : 'sa-muted'">{{ local.newObstacleGroup ? 'SumoObstacles group exists, ready to save' : 'No arena shown, show one above or create a group for a new arena.' }}</span>
              </div>
              <div class="sa-row">
                <button class="sa-btn" ng-disabled="!local.obstaclesArena || local.obstaclesUnpacked" ng-click="lua('sumoAdminUnpackObstacles()')">Unpack obstacles</button>
                <button class="sa-btn" ng-click="lua('sumoAdminOpenWorldEditor()')">Open World Editor</button>
                <button class="sa-btn" ng-disabled="local.newObstacleGroup || local.obstaclesArena" ng-click="lua('sumoAdminCreateObstacleGroup()')">New empty group</button>
              </div>
              <div class="sa-row">
                <button class="sa-btn main" ng-disabled="!validName(form.editArena) || (!local.obstaclesUnpacked && !local.newObstacleGroup)" ng-click="saveObstacles()">Save obstacles to {{ form.editArena || '...' }}</button>
              </div>
              <div class="sa-muted">"Show for editing" unpacks the obstacles into the <b>SumoObstacles</b> group by itself. Move, add or delete objects inside that group in the World Editor. For a brand new arena, start from a new empty group. Saving updates the arena for everyone and keeps a .bak of the old version.</div>
              <div class="sa-warn" ng-if="local.obstaclesArena && form.editArena && local.obstaclesArena !== form.editArena && validName(form.editArena)">
                The shown obstacles are {{ local.obstaclesArena }}'s, saving copies them to {{ form.editArena }}.
              </div>
            </div>

            <div class="sa-sec">
              <h4>3. Goals &amp; spawns</h4>
              <div class="sa-row sa-muted">
                In the scene: <b style="color:#fff">&nbsp;{{ local.sceneGoals }} goals, {{ local.sceneSpawns }} spawns</b>
                <span ng-if="local.editArena">&nbsp;(from {{ local.editArena }})</span>
              </div>
              <div class="sa-row">
                <button class="sa-btn" ng-click="lua('sumoAdminAddPoint(&quot;goal&quot;)')">+ Goal at my car</button>
                <button class="sa-btn" ng-disabled="!local.sceneGoals" ng-click="lua('sumoAdminRemovePoint(&quot;goal&quot;)')">Remove goal</button>
              </div>
              <div class="sa-row">
                <button class="sa-btn" ng-click="lua('sumoAdminAddPoint(&quot;spawn&quot;)')">+ Spawn at my car</button>
                <button class="sa-btn" ng-disabled="!local.sceneSpawns" ng-click="lua('sumoAdminRemovePoint(&quot;spawn&quot;)')">Remove spawn</button>
                <button class="sa-btn" ng-disabled="!local.sceneSpawns" ng-click="lua('sumoAdminTestSpawn()')">Test spawn</button>
              </div>
              <div class="sa-row">
                <button class="sa-btn main" ng-disabled="!validName(form.editArena) || !local.sceneGoals || !local.sceneSpawns" ng-click="savePoints()">Save goals &amp; spawns to {{ form.editArena || '...' }}</button>
              </div>
              <div class="sa-muted">
                Goals are the <b>goal&lt;N&gt;TSStatic</b> markers and spawns the <b>sumoSpawn_&lt;N&gt;</b> waypoints (blue ball, orange arrow = driving direction). Move or rotate them in the World Editor, duplicating a spawn adds one.
                Remove and Test use the marker selected in the World Editor, otherwise the one closest to the camera. Saving replaces all of the arena's goals and spawns with the ones in the scene; a goal's rotation is not used.
              </div>
            </div>

            <div class="sa-sec">
              <h4>4. Pictures</h4>
              <img ng-if="pictures[previewArena()]" ng-src="{{ pictures[previewArena()] }}" style="display:block; width:100%; max-width:320px; margin-bottom:6px;" />
              <div class="sa-row sa-muted" ng-if="pictures[previewArena()]">{{ previewArena() }}</div>
              <div class="sa-row sa-muted" ng-if="!pictures[previewArena()] && isExisting(previewArena())">{{ previewArena() }} has no picture yet.</div>
              <div class="sa-row">
                <button class="sa-btn main" ng-disabled="pictureStatus.busy || server.gameRunning || !local.arenas.length" ng-click="picturesLua('takeAll()')">Take pictures of all arenas</button>
              </div>
              <div class="sa-row">
                <button class="sa-btn" ng-disabled="pictureStatus.busy || server.gameRunning || !isExisting(form.editArena)" ng-click="picturesLua('takeOne(' + luaStr(form.editArena) + ')')">Retake {{ form.editArena || '...' }}</button>
                <button class="sa-btn" ng-disabled="pictureStatus.busy || server.gameRunning || !isExisting(form.editArena)" ng-click="picturesLua('takeFromMyView(' + luaStr(form.editArena) + ')')">Use my current view</button>
              </div>
              <div class="sa-row sa-muted" ng-if="pictureStatus.text">{{ pictureStatus.text }}</div>
              <div class="sa-muted">Shown in the arena vote. Your game loads each arena and takes its picture, the UI disappears for a moment every time. Saving obstacles or goals &amp; spawns retakes the picture of that arena.</div>
              <h4>5. Safezone time</h4>
              <div class="sa-row">
                <input class="sa-in sa-num" type="number" min="10" max="120" ng-model="form.safezoneTime" ng-change="ui.safezoneTimeEdited = true" /> seconds per safezone
                <button class="sa-btn main" ng-disabled="!isExisting(form.editArena) || !form.safezoneTime" ng-click="saveSafezoneTime()">Save time to {{ form.editArena || '...' }}</button>
              </div>
              <div class="sa-warn" ng-if="validName(form.editArena) && !isExisting(form.editArena)">Save the goals and spawns of this new arena first.</div>
              <div class="sa-muted">From 10 to 120 seconds, 30 is the default. Applies from the next round.</div>
              <h4>6. Weather &amp; time</h4>
              <div class="sa-row" style="flex-wrap:wrap;">
                <button class="sa-btn" ng-repeat="t in envThemeNames()" ng-class="{main: env.theme === t}" ng-click="pickEnvTheme(t)">{{ t }}</button>
              </div>
              <div class="sa-row">
                <span style="flex:0 0 70px;">Time</span>
                <input type="range" min="0" max="1" step="0.005" ng-model="env.time" ng-change="envEdited()" style="flex:1;" />
                <span style="flex:0 0 44px; text-align:right;">{{ envClock(env.time) }}</span>
              </div>
              <div class="sa-row">
                <span style="flex:0 0 70px;">Fog</span>
                <input type="range" min="0" max="0.05" step="0.0005" ng-model="env.fog" ng-change="envEdited()" style="flex:1;" />
                <span style="flex:0 0 44px; text-align:right;">{{ (env.fog * 1000) | number:1 }}</span>
              </div>
              <div class="sa-row">
                <span style="flex:0 0 70px;">Clouds</span>
                <input type="range" min="0" max="1" step="0.05" ng-model="env.clouds" ng-change="envEdited()" style="flex:1;" />
                <span style="flex:0 0 44px; text-align:right;">{{ (env.clouds * 100) | number:0 }}%</span>
              </div>
              <label class="sa-check"><input type="checkbox" ng-model="env.snow" ng-change="envEdited()" /> Snow</label>
              <div class="sa-row">
                <span style="flex:0 0 70px;">Lights</span>
                <button class="sa-btn" ng-repeat="l in ['auto', 'on', 'off']" ng-class="{main: (env.lights || 'auto') === l}" ng-click="env.lights = l; envEdited()" title="{{ l === 'auto' ? 'On at night, like the lights of the map' : (l === 'on' ? 'Always on, also during the day' : 'Always off') }}">{{ l }}</button>
              </div>
              <div class="sa-row">
                <span style="flex:0 0 70px;" title="Only for arenas with moving parts">Moving parts</span>
                <button class="sa-btn" ng-repeat="m in motionChoices" ng-disabled="!isExisting(form.editArena)" ng-class="{main: (envArena().motion || 'always') === m.value}" ng-click="saveMotion(m.value)" title="{{ m.title }}">{{ m.label }}</button>
              </div>
              <div class="sa-row">
                <button class="sa-btn main" ng-disabled="!isExisting(form.editArena)" ng-click="saveEnvironment()">Save weather to {{ form.editArena || '...' }}</button>
                <button class="sa-btn" ng-disabled="!isExisting(form.editArena) || !envArena().environment" ng-click="resetEnvironment()">Back to {{ envArena().defaultTheme || 'theme' }} default</button>
                <button class="sa-btn" ng-click="stopEnvPreview()">Stop preview</button>
              </div>
              <div class="sa-row sa-muted" ng-if="envArena().environment">{{ form.editArena }} has its own weather, its theme is {{ envArena().defaultTheme }}.</div>
              <div class="sa-muted">Changes show right away in your game only. Saving applies them for everyone, at the start of every round on this arena and in its picture (retake it to see).</div>
            </div>

            <div class="sa-sec">
              <div class="sa-row">
                <button class="sa-btn" ng-click="cmd('reload arenas')">Reload arenas from server files</button>
                <button class="sa-btn" ng-click="hide()">Hide arena</button>
              </div>
            </div>
          </div>
        </div>
        </div>
      </div>
    `,
    restrict: 'E',
    link: function (scope) {
      scope.local = { admin: false, arenas: [], sceneGoals: 0, sceneSpawns: 0 };
      scope.ui = { tab: 'game', dd: false, ddClass: false, confirmDelete: '', confirmOverwrite: '', confirmRetake: false };
      scope.server = {};
      scope.settings = { admins: [] };
      scope.settingChecks = {
        rounds: [
          { key: 'autoStart', label: 'Auto start rounds' },
          { key: 'randomVehicles', label: 'Random vehicles (a class each round)' },
          { key: 'vehicleSelection', label: 'Let players pick a car of the class (no pick: random car if they have one, else they sit out)' },
          { key: 'arenaVoting', label: 'Arena voting between rounds' },
          { key: 'safezoneEndAlarm', label: 'Safe zone end alarm' },
          { key: 'safezoneArrow', label: '3D arrow to the safe zone (for everyone)' },
        ],
        server: [
          { key: 'chatCommands', label: 'Chat commands for everyone (/sumo)' },
          { key: 'blockConsole', label: 'Block the console' },
          { key: 'blockEditor', label: 'Block the World Editor (admins in the list keep it)' },
        ],
      };
      scope.settingNumbers = [
        { key: 'playersNeededForGame', label: 'players needed for a round', min: 1, max: 64 },
        { key: 'vehicleSelectionTime', label: 'seconds to pick a car', min: 5, max: 120 },
        { key: 'arenaVoteOptions', label: 'arenas to vote on', min: 2, max: 10 },
      ];
      scope.form = { minutes: 5, newAdmin: '', arena: null, editArena: '', cls: '', newClass: '', renameTo: '', carName: '', carNameEdited: false, testArena: '', testClass: '', testWait: 20, safezoneTime: 30 };
      scope.tests = {}; // the tests and the results of the last run

      scope.validName = function (name) { return typeof name === 'string' && /^[A-Za-z0-9_-]+$/.test(name); };
      scope.isExisting = function (name) { return scope.local.arenas.some(a => a.name === name); };
      scope.luaStr = function (s) { return '"' + String(s).replace(/[\\"]/g, '\\$&').replace(/\n/g, ' ') + '"'; };
      // the name players see: the server's list of names, the arenas.json this game has, or the key in words
      scope.splitKey = function (key) {
        return String(key || '').replace(/[_-]+/g, ' ').replace(/([a-z])([A-Z])/g, '$1 $2').replace(/([A-Z])([A-Z][a-z])/g, '$1 $2')
          .replace(/([A-Za-z])([0-9])/g, '$1 $2').replace(/([0-9])([A-Za-z])/g, '$1 $2').replace(/\s+/g, ' ').trim();
      };
      scope.arenaTitle = function (key) {
        const titles = scope.server.arenaTitles;
        if (titles && !Array.isArray(titles) && titles[key]) return titles[key];
        const arena = scope.local.arenas.find(a => a.name === key);
        return arena && arena.title ? arena.title : scope.splitKey(key);
      };
      scope.serverArenas = function () { return (scope.server.arenas || []).slice().sort((a, b) => a.localeCompare(b)); };

      // ---- disabled arenas & classes ----
      // the server sends lists, an empty one can arrive as {}
      scope.toList = function (x) { return Array.isArray(x) ? x : Object.values(x || {}); };
      scope.arenaDisabled = function (name) { return scope.toList(scope.server.disabledArenas).indexOf(name) !== -1; };
      scope.classDisabled = function (name) { return scope.toList(scope.server.disabledClasses).indexOf(name) !== -1; };
      scope.enabledArenaCount = function () { return scope.serverArenas().filter(a => !scope.arenaDisabled(a)).length; };
      scope.enabledClassCount = function () { return scope.classNames().filter(c => scope.classCars(c).length && !scope.classDisabled(c)).length; };
      // show the change right away, the server state confirms it after the command
      function setListed(key, name, disabled) {
        const list = scope.toList(scope.server[key]).filter(n => n !== name);
        if (disabled) list.push(name);
        scope.server[key] = list;
      }
      scope.toggleArena = function (name) {
        const disable = !scope.arenaDisabled(name);
        setListed('disabledArenas', name, disable);
        scope.cmd((disable ? 'disable' : 'enable') + ' arena ' + name);
      };
      scope.enableAllArenas = function () {
        scope.server.disabledArenas = [];
        scope.cmd('enable all arenas');
      };
      scope.toggleClass = function (name) {
        const disable = !scope.classDisabled(name);
        setListed('disabledClasses', name, disable);
        if (disable && scope.server.fixedClass === name) scope.server.fixedClass = '';
        scope.classAction(disable ? 'disable' : 'enable', name);
      };

      // ---- classes ----
      scope.validClass = function (name) { return typeof name === 'string' && name.length <= 40 && /^[A-Za-z0-9 _-]+$/.test(name) && /\S/.test(name); };
      scope.classExists = function (name) { return !!(scope.server.classes && Object.prototype.hasOwnProperty.call(scope.server.classes, name)); };
      scope.classNames = function () { return Object.keys(scope.server.classes || {}).sort((a, b) => a.localeCompare(b)); };
      const carCache = {};
      scope.classCars = function (name) {
        const list = (scope.server.classes || {})[name];
        const paths = Array.isArray(list) ? list : [];
        const key = name + '|' + paths.join('|');
        if (!carCache[key]) {
          carCache[key] = paths.map(function (path) {
            const parts = path.split('/');
            return { path: path, model: parts[1] || '', name: (parts[parts.length - 1] || path).replace(/\.pc$/, '') };
          });
        }
        return carCache[key];
      };
      scope.pickClass = function (name) { scope.form.cls = name; scope.form.renameTo = name; scope.ui.confirmDelete = ''; };
      scope.classAction = function (action, cls, value) {
        scope.lua('sumoAdminClassAction(' + scope.luaStr(action) + ', ' + scope.luaStr(cls) + ', ' + scope.luaStr(value || '') + ')');
      };
      scope.classCrowns = function (name) { // on unless turned off for this class
        const settings = (scope.server.classSettings || {})[name];
        return !(settings && settings.crowns === false);
      };
      scope.setClassCrowns = function (name, on) { scope.classAction('crowns', name, on ? 'true' : 'false'); };
      scope.setFixedClass = function (name) { scope.ui.ddClass = false; scope.classAction('fixed', name); };
      scope.createClass = function () {
        if (!scope.validClass(scope.form.newClass)) return;
        scope.classAction('create', scope.form.newClass);
        scope.form.cls = scope.form.newClass;
        scope.form.renameTo = scope.form.newClass;
        scope.form.newClass = '';
      };
      scope.renameClass = function () {
        if (!scope.validClass(scope.form.renameTo)) return;
        scope.classAction('rename', scope.form.cls, scope.form.renameTo);
        scope.form.cls = scope.form.renameTo;
      };
      scope.deleteClass = function () {
        if (scope.ui.confirmDelete !== scope.form.cls) { scope.ui.confirmDelete = scope.form.cls; return; }
        scope.classAction('delete', scope.form.cls);
        scope.ui.confirmDelete = '';
        scope.form.cls = '';
      };
      scope.isInClass = function (cls, path) { return scope.classCars(cls).some(car => car.path === path); };
      scope.overwriteCar = function (car) {
        if (scope.ui.confirmOverwrite !== car.path) { scope.ui.confirmOverwrite = car.path; return; }
        scope.ui.confirmOverwrite = '';
        scope.lua('sumoAdminOverwriteCar(' + scope.luaStr(car.path) + ')');
      };
      scope.addMyCar = function () {
        const name = (scope.form.carName || scope.local.myCarConfig || scope.local.myCarModel || 'SumoCar').replace(/[^A-Za-z0-9 _-]/g, '');
        scope.lua('sumoAdminAddMyCar(' + scope.luaStr(scope.form.cls) + ', ' + scope.luaStr(name) + ')');
        scope.form.carNameEdited = false;
      };

      scope.lua = function (call) {
        scope.engineLua('extensions.Sumo.' + call);
      };
      scope.engineLua = function (code) { bngApi.engineLua(code); };
      scope.cmd = function (command) {
        scope.lua('sumoAdminCommand(' + scope.luaStr(command) + ')');
      };

      // ---- tests ----
      scope.testAction = function (data) {
        scope.engineLua('extensions.SumoTests.sumoTestAction(' + scope.luaStr(JSON.stringify(data)) + ')');
      };
      function testWait() { return Math.max(1, Math.min(600, parseInt(scope.form.testWait, 10) || 20)); }
      scope.runTests = function (ids) { // no ids runs all of them
        scope.testAction({ action: 'run', tests: ids, arena: scope.form.testArena, class: scope.form.testClass, wait: testWait() });
      };
      // showing the arena of a test would throw away unsaved edits
      scope.editingArena = function () { return !!(scope.local.obstaclesUnpacked || scope.local.sceneSpawns); };
      scope.canRunTests = function () { return !scope.tests.running && !scope.server.gameRunning && !scope.editingArena(); };
      scope.testEstimate = function () {
        const classes = scope.form.testClass ? [scope.form.testClass] : scope.classNames();
        const cars = classes.reduce((sum, c) => sum + scope.classCars(c).length, 0);
        const count = cars * (scope.form.testArena ? 1 : scope.serverArenas().length);
        const minutes = Math.ceil(count * (testWait() + 7) / 60); // spawning and removing the cars takes about 7 seconds
        const time = minutes < 90 ? minutes + ' min' : (minutes / 60).toFixed(1) + ' hours';
        return count + (count === 1 ? ' check' : ' checks') + ', about ' + time;
      };
      scope.$on('sumoTestState', function (_, state) {
        scope.$evalAsync(function () { scope.tests = state || {}; });
      });

      // ---- settings ----
      // the form is filled from the server until you change something, then it waits for Save or Undo
      scope.fromEnv = function (key) { return !!(scope.server.settingsFromEnv && scope.server.settingsFromEnv[key]); };
      scope.anyFromEnv = function () { return Object.keys(scope.server.settingsFromEnv || {}).length > 0; };
      scope.touch = function () { scope.ui.settingsDirty = true; };
      scope.revertSettings = function () {
        const s = scope.server.settings || {};
        scope.settings = Object.assign({}, s, { admins: (s.admins || []).slice() });
        scope.ui.settingsDirty = false;
      };
      scope.addAdmin = function (name) {
        name = String(name || '').trim();
        if (!name || scope.settings.admins.indexOf(name) !== -1) return;
        scope.settings.admins.push(name);
        scope.touch();
      };
      scope.removeAdmin = function (index) { scope.settings.admins.splice(index, 1); scope.touch(); };
      scope.playersNotAdmin = function () {
        return (scope.server.players || []).filter(p => scope.settings.admins.indexOf(p) === -1).sort((a, b) => a.localeCompare(b));
      };
      scope.saveSettings = function () {
        const out = {};
        Object.keys(scope.settings).forEach(function (key) {
          if (scope.fromEnv(key)) return; // the environment variable wins anyway
          out[key] = scope.settings[key];
        });
        scope.settingNumbers.forEach(function (n) {
          if (out[n.key] === undefined) return;
          const v = parseInt(out[n.key], 10);
          out[n.key] = isNaN(v) ? n.min : Math.max(n.min, Math.min(n.max, v));
        });
        out.admins = scope.settings.admins.slice();
        scope.lua('sumoAdminSaveSettings(' + scope.luaStr(JSON.stringify(out)) + ')');
        scope.ui.settingsDirty = false;
        $timeout(function () { scope.lua('getSumoAdminState(true)'); }, 500);
      };

      // ---- scores ----
      scope.scores = null; // null until the server answered
      scope.scoresLocked = false;
      scope.openScores = function () {
        scope.ui.tab = 'scores';
        scope.lua('getSumoAdminScores()');
      };
      scope.$on('sumoAdminScores', function (_, data) {
        scope.$evalAsync(function () {
          scope.scores = scope.toList((data || {}).scores);
          scope.scoresLocked = (data || {}).locked === true;
        });
      });

      scope.close = function () { scope.lua('openSumoAdminMenu(false)'); };

      scope.startGame = function () {
        const minutes = Math.max(1, Math.min(60, parseInt(scope.form.minutes, 10) || 5));
        scope.cmd('start ' + minutes);
      };

      // ---- pictures ----
      scope.pictures = {};
      scope.pictureStatus = { busy: false, text: '' };
      // while pictures are taken the last new one, otherwise the one of the chosen arena
      scope.previewArena = function () { return (scope.pictureStatus.busy && scope.pictureStatus.arena) || scope.form.editArena; };
      scope.picturesLua = function (call) { bngApi.engineLua('extensions.SumoPictures.' + call); };
      scope.$on('sumoArenaPictures', function (_, pictures) {
        scope.$evalAsync(function () { scope.pictures = pictures || {}; });
      });
      scope.carPictures = {};
      scope.$on('sumoCarPictures', function (_, pictures) { // config path -> path of its picture
        scope.$evalAsync(function () { scope.carPictures = pictures || {}; });
      });
      scope.carThumb = function (path) {
        return { 'background-image': scope.carPictures[path] ? "url('" + scope.carPictures[path] + "')" : 'none' };
      };
      scope.allCars = function () { // a car can be in more than one class
        const paths = {};
        scope.classNames().forEach(function (c) { scope.classCars(c).forEach(function (car) { paths[car.path] = true; }); });
        return Object.keys(paths);
      };
      scope.retakeAllCars = function () {
        scope.ui.confirmRetake = false;
        scope.picturesLua('takeAllCars()');
      };
      scope.$on('sumoPictureStatus', function (_, state) {
        scope.$evalAsync(function () { scope.pictureStatus = state || {}; });
      });

      scope.pickArena = function (name) { scope.form.editArena = name; };

      scope.editArena = function (name) {
        if (!scope.isExisting(name)) return;
        scope.form.editArena = name;
        scope.ui.tab = 'arenas';
        scope.lua('sumoAdminEditArena(' + scope.luaStr(name) + ')');
      };

      scope.hide = function () {
        scope.cmd('hide');
        scope.lua('sumoAdminHideMarkers()');
      };

      scope.saveObstacles = function () {
        if (!scope.validName(scope.form.editArena)) return;
        scope.cmd('save obstacles ' + scope.form.editArena);
      };

      // the safezone time field shows the time of the picked arena, until you type another one
      scope.$watch(function () {
        const arena = scope.local.arenas.find(a => a.name === scope.form.editArena);
        return scope.form.editArena + '/' + (arena ? arena.safezoneTime : '');
      }, function () {
        const arena = scope.local.arenas.find(a => a.name === scope.form.editArena);
        if (scope.ui.safezoneTimeEdited && scope.ui.safezoneTimeArena === scope.form.editArena) return;
        scope.ui.safezoneTimeEdited = false;
        scope.ui.safezoneTimeArena = scope.form.editArena;
        scope.form.safezoneTime = arena ? arena.safezoneTime : 30;
      });

      // the name field follows the picked arena, unless you are typing a new one for it
      scope.$watch(function () {
        const arena = scope.local.arenas.find(a => a.name === scope.form.editArena);
        return scope.form.editArena + '/' + (arena ? arena.ownTitle : '');
      }, function () {
        const arena = scope.local.arenas.find(a => a.name === scope.form.editArena);
        if (scope.ui.arenaTitleEdited && scope.ui.arenaTitleArena === scope.form.editArena) return;
        scope.ui.arenaTitleEdited = false;
        scope.ui.arenaTitleArena = scope.form.editArena;
        scope.form.arenaTitle = arena && arena.ownTitle ? arena.ownTitle : '';
      });
      scope.saveArenaTitle = function () {
        if (!scope.isExisting(scope.form.editArena)) return;
        scope.ui.arenaTitleEdited = false;
        scope.engineLua('extensions.SumoArenaNames.save(' + scope.luaStr(scope.form.editArena) + ', ' + scope.luaStr(scope.form.arenaTitle || '') + ')');
      };

      // ---- weather & time of the edited arena, see lua/ge/extensions/SumoEnvironment.lua ----
      scope.env = { theme: 'day', time: 0.08, fog: 0.001, clouds: 0.15, snow: false, lights: 'auto' };
      scope.envArena = function () { return scope.local.arenas.find(a => a.name === scope.form.editArena) || {}; };
      scope.envThemeNames = function () { return Object.keys(scope.local.environmentThemes || {}).sort(); };
      scope.envClock = function (time) { // 0 is noon, 0.5 midnight
        const minutes = Math.round(((12 + (parseFloat(time) || 0) * 24) % 24) * 60) % 1440;
        return String(Math.floor(minutes / 60)).padStart(2, '0') + ':' + String(minutes % 60).padStart(2, '0');
      };
      function envValues(theme, override) { // a theme's values with an arena's own on top
        const values = Object.assign({ theme: theme }, (scope.local.environmentThemes || {})[theme] || {});
        ['time', 'fog', 'clouds', 'snow', 'lights'].forEach(function (key) { if (override && override[key] !== undefined) values[key] = override[key]; });
        return values;
      }
      function envNumbers() {
        return { theme: scope.env.theme, time: parseFloat(scope.env.time) || 0, fog: parseFloat(scope.env.fog) || 0, clouds: parseFloat(scope.env.clouds) || 0, snow: !!scope.env.snow, lights: scope.env.lights || 'auto' };
      }
      function previewEnv() { scope.engineLua('extensions.SumoEnvironment.preview(' + scope.luaStr(JSON.stringify(envNumbers())) + ')'); }
      function loadEnv() { // what the picked arena has saved
        const arena = scope.envArena();
        const own = arena.environment || {};
        const themes = scope.local.environmentThemes || {};
        const theme = themes[own.theme] ? own.theme : (arena.defaultTheme || 'day');
        scope.env = envValues(theme, own);
      }
      // the fields show what the picked arena has, until you change one
      scope.$watch(function () {
        const arena = scope.envArena();
        return scope.form.editArena + '/' + JSON.stringify(arena.environment || null) + '/' + scope.envThemeNames().length;
      }, function () {
        if (scope.ui.envEdited && scope.ui.envArena === scope.form.editArena) return;
        scope.ui.envEdited = false;
        scope.ui.envArena = scope.form.editArena;
        loadEnv();
      });
      scope.envEdited = function () { scope.ui.envEdited = true; scope.ui.envArena = scope.form.editArena; previewEnv(); };
      scope.pickEnvTheme = function (theme) { scope.env = envValues(theme); scope.envEdited(); };
      scope.saveEnvironment = function () { // only what differs from the arena's theme, nothing when it is the theme
        const arena = scope.envArena();
        const values = envNumbers();
        const theme = envValues(values.theme);
        const override = {};
        if (values.theme !== (arena.defaultTheme || 'day')) override.theme = values.theme;
        ['time', 'fog', 'clouds'].forEach(function (key) { if (Math.abs(values[key] - (theme[key] || 0)) > 1e-6) override[key] = values[key]; });
        if (values.snow !== !!theme.snow) override.snow = values.snow;
        if (values.lights !== (theme.lights || 'auto')) override.lights = values.lights;
        scope.ui.envEdited = false;
        const json = Object.keys(override).length ? JSON.stringify(override) : 'null';
        scope.engineLua('extensions.SumoEnvironment.save(' + scope.luaStr(scope.form.editArena) + ', ' + scope.luaStr(json) + ')');
      };
      scope.resetEnvironment = function () {
        scope.ui.envEdited = false;
        scope.engineLua('extensions.SumoEnvironment.save(' + scope.luaStr(scope.form.editArena) + ', "null")');
        scope.env = envValues(scope.envArena().defaultTheme || 'day');
      };
      // when the moving parts of the edited arena move, saved right away (no preview): see Server/Sumo/SumoMovers.lua
      scope.motionChoices = [
        { value: 'always', label: 'always', title: 'Moving as soon as they are there: in the editor, the vote picture and between rounds too' },
        { value: 'round', label: 'only during rounds', title: 'Standing still until GO' },
        { value: 'off', label: 'off', title: 'Never moving' },
      ];
      scope.saveMotion = function (motion) {
        const arena = scope.envArena();
        if (!arena.name) return;
        arena.motion = motion;
        scope.engineLua('extensions.SumoMovers.saveMotion(' + scope.luaStr(arena.name) + ', ' + scope.luaStr(motion) + ')');
      };
      scope.stopEnvPreview = function () {
        scope.ui.envEdited = false;
        loadEnv();
        scope.engineLua('extensions.SumoEnvironment.stopPreview()');
      };

      scope.saveSafezoneTime = function () {
        const seconds = Math.max(10, Math.min(120, parseInt(scope.form.safezoneTime, 10) || 30));
        scope.form.safezoneTime = seconds;
        scope.ui.safezoneTimeEdited = false;
        scope.cmd('safezone time ' + scope.form.editArena + ' ' + seconds);
      };

      scope.savePoints = function () {
        if (!scope.validName(scope.form.editArena)) return;
        scope.lua('sumoAdminSavePoints(' + scope.luaStr(scope.form.editArena) + ')');
        $timeout(function () { scope.lua('sumoAdminRefreshPoints()'); }, 1500); // the saved arena comes back from the server
      };

      scope.$on('sumoAdminLocalState', function (_, state) {
        scope.$evalAsync(function () {
          scope.local = Object.assign({}, scope.local, state);
          if (!scope.form.carNameEdited) scope.form.carName = (state.myCarConfig || '').replace(/[^A-Za-z0-9 _-]/g, '');
          if (!scope.form.cls && state.myClassCar) { // open the class of the car you are driving
            const cls = scope.classNames().find(c => scope.isInClass(c, state.myClassCar));
            if (cls) scope.pickClass(cls);
          }
          if (!scope.form.editArena && state.obstaclesArena) scope.form.editArena = state.obstaclesArena;
        });
      });

      scope.$on('sumoAdminServerState', function (_, state) {
        scope.$evalAsync(function () {
          scope.server = state || {};
          if (!scope.ui.settingsDirty && scope.server.settings) scope.revertSettings();
          if (scope.server.roundMinutes && !scope.server.gameRunning) scope.form.minutes = Math.round(scope.server.roundMinutes);
          if (scope.form.arena === null) scope.form.arena = scope.server.fixedArena || ''; // empty is random, so only fill it in once
          if (!scope.form.editArena && scope.server.arena) scope.form.editArena = scope.server.arena;
        });
      });

      // the local state is cheap (no network), the server state is refreshed less often and after every command
      let ticks = 0;
      const poll = $interval(function () {
        ticks++;
        scope.lua('getSumoAdminState(' + (ticks % 5 === 0) + ')');
        if (ticks % 5 === 0 && scope.ui.tab === 'scores') scope.lua('getSumoAdminScores()');
      }, 1000);
      scope.$on('$destroy', function () { $interval.cancel(poll); });

      scope.lua('getSumoAdminState(true)');
      scope.picturesLua('sendToUi()');
    }
  };
}]);
