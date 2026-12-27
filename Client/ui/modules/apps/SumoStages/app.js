// Stage UI of the Sumo gamemode. One app for every stage, the server decides which one is shown:
//  - arenaVote:     vote for the next arena (auto mode, arenaVoting setting)
//  - vehicleSelect: pick a vehicle of this round's random class (randomVehicles + vehicleSelection settings)
//  - spectator:     during a round, for players that are eliminated or not playing
// To add a stage (e.g. a team selection): send it from the server with setSumoStage("teamSelect", {...}),
// add it to pickView() and add a <div ng-if="view === 'teamSelect'"> screen below.
angular.module('beamng.apps')
.directive('sumostages', [function () {
  return {
    template: `
    <div class="ss-root">
      <style>
        .ss-root { position:absolute; top:0; left:0; width:100%; height:100%; pointer-events:none; font-family:Roboto, sans-serif; color:#fff; }
        .ss-screen { pointer-events:auto; position:absolute; top:0; left:0; right:0; bottom:0; margin:auto; max-width:1200px; max-height:100%;
          display:flex; flex-direction:column; padding:22px 28px; box-sizing:border-box;
          background:linear-gradient(180deg, rgba(8,10,14,0.92), rgba(8,10,14,0.78)); border-top:4px solid #f5a623; }
        .ss-header { display:flex; align-items:flex-end; }
        .ss-kicker { font-size:14px; letter-spacing:3px; text-transform:uppercase; color:#f5a623; font-weight:700; }
        .ss-title { font-size:40px; font-weight:900; text-transform:uppercase; letter-spacing:1px; line-height:1.1; }
        .ss-timer { margin-left:auto; font-size:44px; font-weight:900; font-variant-numeric:tabular-nums; }
        .ss-timer small { font-size:18px; opacity:0.7; margin-left:2px; }
        .ss-timer.ss-urgent { color:#ff4d4d; }
        .ss-progress { height:4px; background:rgba(255,255,255,0.12); margin:12px 0 18px; }
        .ss-progress > div { height:100%; background:#f5a623; transition:width 1s linear; }
        .ss-grid { display:flex; flex-wrap:wrap; gap:14px; overflow-y:auto; flex:1 1 auto; align-content:flex-start; }
        .ss-card { position:relative; cursor:pointer; background:rgba(255,255,255,0.06); border:2px solid rgba(255,255,255,0.08);
          transition:transform 0.12s, border-color 0.12s, background 0.12s; box-sizing:border-box; }
        .ss-card:hover { transform:translateY(-3px); border-color:rgba(255,255,255,0.45); background:rgba(255,255,255,0.1); }
        .ss-card.ss-focus { outline:3px solid #fff; outline-offset:-3px; background:rgba(255,255,255,0.16); }
        .ss-card.ss-mine { border-color:#f5a623; background:rgba(245,166,35,0.16); }
        .ss-badge { position:absolute; top:8px; right:8px; background:#f5a623; color:#111; font-size:11px; font-weight:900;
          letter-spacing:1px; padding:3px 7px; text-transform:uppercase; }
        .ss-arena { flex:1 1 220px; display:flex; flex-direction:column; }
        .ss-arena .ss-preview { height:auto; aspect-ratio:16/9; }
        .ss-arena-body { padding:14px 18px 16px; flex:1; display:flex; flex-direction:column; }
        .ss-arena.ss-leading .ss-votebar > div { background:#4cd964; }
        .ss-arena-name { font-size:22px; font-weight:900; text-transform:uppercase; flex:1; word-break:break-word; }
        .ss-votebar { height:8px; background:rgba(255,255,255,0.12); margin:12px 0 8px; }
        .ss-votebar > div { height:100%; background:#f5a623; transition:width 0.3s; }
        .ss-card-foot { font-size:14px; opacity:0.85; }
        .ss-vehicle { flex:0 1 210px; display:flex; flex-direction:column; }
        .ss-preview { height:118px; background:rgba(0,0,0,0.35) center/cover no-repeat; display:flex; align-items:center; justify-content:center;
          font-size:46px; font-weight:900; color:rgba(255,255,255,0.25); text-transform:uppercase; }
        .ss-vehicle-body { padding:10px 12px 12px; }
        .ss-brand { font-size:12px; text-transform:uppercase; letter-spacing:2px; opacity:0.7; }
        .ss-model { font-size:19px; font-weight:800; line-height:1.15; }
        .ss-config { font-size:13px; opacity:0.85; margin-top:2px; }
        .ss-stats { font-size:12px; opacity:0.7; margin-top:6px; }
        .ss-pickers { margin-top:8px; display:flex; flex-wrap:wrap; gap:4px; }
        .ss-chip { font-size:11px; padding:2px 6px; background:rgba(255,255,255,0.14); }
        .ss-chip.ss-me { background:#f5a623; color:#111; font-weight:700; }
        .ss-footer { margin-top:14px; display:flex; align-items:flex-start; gap:20px; font-size:14px; }
        .ss-footer .ss-desc { flex:1; opacity:0.8; max-height:60px; overflow:hidden; }
        .ss-footer .ss-ready { white-space:nowrap; opacity:0.9; }
        .ss-hint { margin-top:14px; font-size:14px; opacity:0.7; }
        .ss-spectator { pointer-events:auto; position:absolute; bottom:0; left:0; right:0; margin:auto; width:100%;
          padding:12px 18px 14px; box-sizing:border-box; text-align:center;
          background:linear-gradient(180deg, rgba(8,10,14,0.88), rgba(8,10,14,0.7)); border-top:3px solid #f5a623; }
        .ss-spectator.ss-dead { border-top-color:#ff4d4d; }
        .ss-spectator.ss-dead .ss-kicker { color:#ff4d4d; }
        .ss-spec-row { display:flex; align-items:center; justify-content:center; margin:4px 0 6px; }
        .ss-spec-name { flex:1; font-size:28px; font-weight:900; text-transform:uppercase; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
        .ss-arrow { background:rgba(255,255,255,0.1); border:none; color:#fff; font-size:22px; width:40px; height:40px; cursor:pointer; }
        .ss-arrow:hover { background:rgba(255,255,255,0.25); }
        .ss-spec-foot { display:flex; align-items:center; justify-content:center; gap:14px; font-size:14px; }
        .ss-button { background:rgba(255,255,255,0.12); border:none; color:#fff; padding:5px 12px; cursor:pointer; font-size:13px; }
        .ss-button:hover { background:rgba(255,255,255,0.25); }
        .ss-toggle { cursor:pointer; display:flex; align-items:center; gap:8px; }
        .ss-switch { flex:0 0 40px; height:22px; border-radius:11px; background:rgba(255,255,255,0.2); position:relative; transition:background 0.15s; }
        .ss-switch:after { content:''; position:absolute; top:3px; left:3px; width:16px; height:16px; border-radius:50%; background:#fff; transition:left 0.15s; }
        .ss-toggle.on .ss-switch { background:#f5a623; }
        .ss-toggle.on .ss-switch:after { left:21px; }
        .ss-dpad { width:12px; height:12px; color:#fff; vertical-align:-1px; flex:0 0 auto; }
        .ss-dpad .ss-dpad-cross { opacity:0.3; }
        .ss-dpad-side { width:14px; height:14px; margin:0 8px; opacity:0.85; }
        .ss-dpad-off { visibility:hidden; } /* keeps its space, the arrows don't move when it shows */
        .ss-button .ss-dpad { margin-right:6px; }
      </style>

      <!-- Arena vote -->
      <div ng-if="view === 'arenaVote'" class="ss-screen">
        <div class="ss-header">
          <div>
            <div class="ss-kicker">Next round</div>
            <div class="ss-title">Vote for the arena</div>
          </div>
          <div class="ss-timer" ng-class="{'ss-urgent': stage.timeLeft <= 5}">{{stage.timeLeft}}<small>s</small></div>
        </div>
        <div class="ss-progress"><div ng-style="{width: progress + '%'}"></div></div>
        <div class="ss-grid">
          <div class="ss-card ss-arena" ng-repeat="opt in arenaOptions"
               ng-class="{'ss-mine': opt.mine, 'ss-leading': opt.leading, 'ss-focus': opt.index === focusIndex}" ng-click="voteArena(opt.index)">
            <div class="ss-badge" ng-if="opt.mine">Your vote</div>
            <div class="ss-preview" ng-style="opt.picture ? {'background-image': 'url(\\'' + opt.picture + '\\')'} : {}">
              <span ng-if="!opt.picture">{{opt.name.charAt(0)}}</span>
            </div>
            <div class="ss-arena-body">
              <div class="ss-arena-name">{{opt.title}}</div>
              <div class="ss-votebar"><div ng-style="{width: (opt.share * 100) + '%'}"></div></div>
              <div class="ss-card-foot">{{opt.votes}} vote{{opt.votes === 1 ? '' : 's'}}</div>
            </div>
          </div>
        </div>
        <div class="ss-hint">Click an arena to vote, or use the d-pad and A / Cross on a controller. You can change your vote until the timer runs out. Ties are decided randomly.</div>
      </div>

      <!-- Vehicle selection -->
      <div ng-if="view === 'vehicleSelect'" class="ss-screen">
        <div class="ss-header">
          <div>
            <div class="ss-kicker">{{stage.arenaName || stage.arena}} · {{stage.class}}</div>
            <div class="ss-title">{{hasCar ? 'Pick a car' : 'Pick a car to join'}}</div>
          </div>
          <div class="ss-timer" ng-class="{'ss-urgent': stage.timeLeft <= 5}">{{stage.timeLeft}}<small>s</small></div>
        </div>
        <div class="ss-progress"><div ng-style="{width: progress + '%'}"></div></div>
        <div class="ss-grid">
          <div class="ss-card ss-vehicle" ng-repeat="opt in vehicleOptions"
               ng-class="{'ss-mine': opt.mine, 'ss-focus': opt.index === focusIndex}" ng-click="chooseVehicle(opt.index)"
               ng-mouseenter="setHover(opt)" ng-mouseleave="setHover(null)">
            <div class="ss-badge" ng-if="opt.mine">Selected</div>
            <div class="ss-preview" ng-style="opt.preview ? {'background-image': 'url(\\'' + opt.preview + '\\')'} : {}">
              <span ng-if="!opt.preview">{{(opt.modelName || opt.model || '?').charAt(0)}}</span>
            </div>
            <div class="ss-vehicle-body">
              <div class="ss-brand">{{opt.brand || ''}}</div>
              <div class="ss-model">{{opt.modelName || opt.model}}</div>
              <div class="ss-config">{{opt.name}}</div>
              <div class="ss-stats" ng-if="opt.power || opt.weight || opt.drivetrain">
                <span ng-if="opt.power">{{opt.power | number:0}} hp</span>
                <span ng-if="opt.weight"> · {{opt.weight | number:0}} kg</span>
                <span ng-if="opt.drivetrain"> · {{opt.drivetrain}}</span>
              </div>
              <div class="ss-pickers" ng-if="opt.pickers.length">
                <span class="ss-chip" ng-repeat="p in opt.pickers" ng-class="{'ss-me': p === me}">{{p}}</span>
              </div>
            </div>
          </div>
        </div>
        <div class="ss-footer">
          <div class="ss-desc">{{footerText()}}</div>
          <div class="ss-ready">{{readyCount}} / {{playerCount}} joining</div>
        </div>
      </div>

      <!-- Spectator bar -->
      <div ng-if="view === 'spectator'" class="ss-spectator" ng-class="{'ss-dead': spectator.eliminated}">
        <div class="ss-kicker"><span ng-if="spectator.arena">{{spectator.arena}} · </span>{{spectator.eliminated ? 'Eliminated · spectating' : 'Round in progress · spectating'}}</div>
        <div class="ss-spec-row">
          <svg class="ss-dpad ss-dpad-side" ng-class="{'ss-dpad-off': !pad.active}" viewBox="0 0 14 14"><path class="ss-dpad-cross" fill="currentColor" d="M5 0h4v5h5v4H9v5H5V9H0V5h5z"/><rect fill="currentColor" x="0" y="5" width="5" height="4"/></svg>
          <button class="ss-arrow" ng-click="cycle(-1)">&#x276E;</button>
          <div class="ss-spec-name">{{spectator.target || 'Free camera'}}</div>
          <button class="ss-arrow" ng-click="cycle(1)">&#x276F;</button>
          <svg class="ss-dpad ss-dpad-side" ng-class="{'ss-dpad-off': !pad.active}" viewBox="0 0 14 14"><path class="ss-dpad-cross" fill="currentColor" d="M5 0h4v5h5v4H9v5H5V9H0V5h5z"/><rect fill="currentColor" x="9" y="5" width="5" height="4"/></svg>
        </div>
        <div class="ss-spec-foot">
          <span>{{spectator.aliveCount}} of {{spectator.total}} alive</span>
          <button class="ss-button" ng-if="spectator.target" ng-click="freeCam()"><svg class="ss-dpad" ng-if="pad.active" viewBox="0 0 14 14"><path class="ss-dpad-cross" fill="currentColor" d="M5 0h4v5h5v4H9v5H5V9H0V5h5z"/><rect fill="currentColor" x="5" y="9" width="4" height="5"/></svg>Free camera</button>
          <span ng-if="!spectator.inRound && spectator.pickToJoin">Pick a car before the next round to join</span>
          <div class="ss-toggle" ng-if="!spectator.inRound && !spectator.pickToJoin" ng-class="{on: spectator.joinNextRound}" ng-click="toggleJoinNextRound()">
            <span>Join next round</span>
            <div class="ss-switch"></div>
          </div>
        </div>
      </div>
    </div>
    `,
    replace: true,
    restrict: 'EA',
    link: function (scope, element) {
      scope.view = null;
      scope.stage = {name: 'idle'};
      scope.spectator = {active: false};
      scope.me = '';
      scope.pictures = {};
      scope.carPictures = {};
      scope.hover = null;
      scope.focusIndex = 0; // option highlighted with the d-pad, 0 until one is pressed
      scope.pad = {active: false}; // the controller is in use: small d-pad glyphs on the spectator bar's buttons
      let padTimer = null;
      let padBar = null; // what SumoGamepad was last told: 'off', 'free' or 'following'

      function asArray(value) {
        if (Array.isArray(value)) return value;
        return value && typeof value === 'object' ? Object.values(value) : [];
      }

      function asMap(value) { // empty Lua tables can arrive as []
        return value && typeof value === 'object' && !Array.isArray(value) ? value : {};
      }

      // Lua turns the d-pad and A/Cross on while a selection screen is shown
      function setSelectorShown(shown) {
        bngApi.engineLua(`extensions.Sumo.setSelectorShown(${shown})`);
      }

      // The card next to cards[from] in a direction, or from itself at the edge. Left and right go through all cards in
      // reading order, up and down to the closest card of the next row.
      function nextCard(cards, from, key) {
        if (key === 'left') return Math.max(0, from - 1);
        if (key === 'right') return Math.min(cards.length - 1, from + 1);
        const rects = cards.map(card => card.getBoundingClientRect());
        const centerX = rect => rect.left + rect.width / 2;
        const down = key === 'down';
        const current = rects[from];
        // half a card of margin, a hovered card is moved up a bit
        const beyond = rects.map((rect, i) => i).filter(i => (down ? rects[i].top - current.top : current.top - rects[i].top) > current.height / 2);
        if (!beyond.length) return from;
        const rowTop = down ? Math.min(...beyond.map(i => rects[i].top)) : Math.max(...beyond.map(i => rects[i].top));
        const distance = i => Math.abs(centerX(rects[i]) - centerX(current));
        return beyond.filter(i => Math.abs(rects[i].top - rowTop) < current.height / 2)
          .reduce((best, i) => distance(i) < distance(best) ? i : best);
      }

      function onSelectorKey(key) {
        const voting = scope.view === 'arenaVote';
        const options = voting ? scope.arenaOptions : scope.view === 'vehicleSelect' ? scope.vehicleOptions : [];
        if (!options.length) return;
        if (!options.some(opt => opt.index === scope.focusIndex)) { // the first key press only shows the highlight
          scope.focusIndex = (options.find(opt => opt.mine) || options[0]).index;
        } else if (key === 'select') {
          if (voting) scope.voteArena(scope.focusIndex); else scope.chooseVehicle(scope.focusIndex);
          return;
        } else {
          const cards = Array.from(element[0].querySelectorAll('.ss-card'));
          if (cards.length !== options.length) return;
          scope.focusIndex = nextCard(cards, scope.focusIndex - 1, key) + 1;
        }
        const card = element[0].querySelectorAll('.ss-card')[scope.focusIndex - 1];
        if (card) card.scrollIntoView({block: 'nearest'});
      }

      // Lua turns the d-pad on while the spectator bar is shown (SumoGamepad extension)
      function updatePadBar() {
        const bar = scope.view !== 'spectator' ? 'off' : scope.spectator.target ? 'following' : 'free';
        if (bar === padBar) return;
        padBar = bar;
        bngApi.engineLua(`if extensions.SumoGamepad then extensions.SumoGamepad.setBarShown(${bar !== 'off'}, ${bar === 'following'}) end`);
      }

      function pickView() {
        if (scope.stage.name === 'arenaVote') return 'arenaVote';
        if (scope.stage.name === 'vehicleSelect') return 'vehicleSelect';
        if (scope.spectator && scope.spectator.active) return 'spectator';
        return null;
      }

      function refresh() {
        const stage = scope.stage;
        const lastView = scope.view;
        scope.view = pickView();
        if (scope.view !== lastView) {
          scope.focusIndex = 0;
          setSelectorShown(scope.view === 'arenaVote' || scope.view === 'vehicleSelect');
        }
        updatePadBar();
        const duration = stage.duration || stage.timeLeft || 1;
        scope.progress = Math.max(0, Math.min(100, ((stage.timeLeft || 0) / duration) * 100));

        if (scope.view === 'arenaVote') {
          const votes = asMap(stage.votes);
          const counts = {};
          let total = 0;
          Object.keys(votes).forEach(name => { counts[votes[name]] = (counts[votes[name]] || 0) + 1; total++; });
          const best = Math.max(0, ...Object.values(counts));
          const titles = asArray(stage.optionNames); // the names players see, the options are the arenas' keys
          scope.arenaOptions = asArray(stage.options).map((name, i) => {
            const count = counts[i + 1] || 0;
            return {
              index: i + 1,
              name: name,
              title: titles[i] || name,
              picture: scope.pictures[name],
              votes: count,
              share: total ? count / total : 0,
              mine: votes[scope.me] === i + 1,
              leading: best > 0 && count === best
            };
          });
        }

        if (scope.view === 'vehicleSelect') {
          const picks = asMap(stage.picks);
          const players = asArray(stage.players);
          const withCar = asArray(stage.withCar); // in without a pick, with a random car
          scope.hasCar = withCar.includes(scope.me);
          scope.vehicleOptions = asArray(stage.options).map((opt, i) => Object.assign({}, opt, {
            index: i + 1,
            preview: scope.carPictures[opt.path] || opt.preview, // without its own picture: the game's one of the model
            mine: picks[scope.me] === i + 1,
            pickers: Object.keys(picks).filter(name => picks[name] === i + 1).sort()
          }));
          scope.mineVehicle = scope.vehicleOptions.find(opt => opt.mine) || null;
          scope.playerCount = players.length;
          scope.readyCount = players.filter(name => picks[name] !== undefined || withCar.includes(name)).length;
        } else {
          scope.hover = null;
        }
      }

      scope.$on('sumoStageState', function (event, data) {
        scope.$evalAsync(function () {
          data = data || {};
          scope.stage = data.stage || {name: 'idle'};
          scope.spectator = data.spectator || {active: false};
          scope.me = data.me || '';
          refresh();
        });
      });

      scope.$on('sumoArenaPictures', function (event, pictures) { // arena name -> path of its picture
        scope.$evalAsync(function () {
          scope.pictures = asMap(pictures);
          refresh();
        });
      });

      scope.$on('sumoCarPictures', function (event, pictures) { // config path -> path of its picture
        scope.$evalAsync(function () {
          scope.carPictures = asMap(pictures);
          refresh();
        });
      });

      scope.setHover = function (opt) { scope.hover = opt; };

      scope.footerText = function () {
        const opt = scope.hover || (scope.vehicleOptions || []).find(o => o.index === scope.focusIndex) || scope.mineVehicle;
        if (opt && opt.description) return opt.description;
        if (scope.mineVehicle) return "You're in! You can still change your car until the timer runs out.";
        if (scope.hasCar) return "You're in! If you don't pick, you get a random vehicle of this class.";
        return 'Pick a car to join. No pick means you sit this round out.';
      };

      scope.$on('sumoSelectorKey', function (event, key) {
        scope.$evalAsync(function () { onSelectorKey(key); });
      });

      // The glyphs show for a few seconds after a d-pad press (SumoGamepad sends 'sumoPadState' {seconds}), and go
      // right away when the mouse moves or a key is pressed
      function setPadActive(active, seconds) {
        if (padTimer) clearTimeout(padTimer);
        padTimer = null;
        if (active) padTimer = setTimeout(() => setPadActive(false), seconds * 1000);
        if (scope.pad.active !== active) scope.$evalAsync(function () { scope.pad = {active: active}; });
      }
      function onOtherInput() { if (scope.pad.active || padTimer) setPadActive(false); }

      scope.$on('sumoPadState', function (event, data) {
        const seconds = Number(data && data.seconds) || 0;
        setPadActive(seconds > 0, seconds);
      });
      const page = typeof window !== 'undefined' ? window : null;
      const OTHER_INPUT = ['mousemove', 'mousedown', 'keydown'];
      if (page) OTHER_INPUT.forEach(name => page.addEventListener(name, onOtherInput));

      scope.$on('$destroy', function () {
        if (padTimer) clearTimeout(padTimer);
        if (page) OTHER_INPUT.forEach(name => page.removeEventListener(name, onOtherInput));
        bngApi.engineLua('if extensions.SumoGamepad then extensions.SumoGamepad.setBarShown(false, false) end');
        setSelectorShown(false);
      });

      scope.voteArena = function (index) {
        bngApi.engineLua(`extensions.Sumo.sumoVoteArena(${Number(index)})`);
      };

      scope.chooseVehicle = function (index) {
        bngApi.engineLua(`extensions.Sumo.sumoChooseVehicle(${Number(index)})`);
      };

      scope.cycle = function (direction) {
        bngApi.engineLua(`extensions.Sumo.sumoSpectateCycle(${direction > 0 ? 1 : -1})`);
      };

      scope.freeCam = function () {
        bngApi.engineLua('extensions.Sumo.sumoStopSpectating()');
      };

      scope.toggleJoinNextRound = function () {
        bngApi.engineLua(`extensions.Sumo.setJoinNextRound(${!scope.spectator.joinNextRound})`);
      };

      bngApi.engineLua('extensions.Sumo.requestSumoStageUi()');
      bngApi.engineLua('extensions.SumoPictures.sendToUi()');
    }
  };
}]);
