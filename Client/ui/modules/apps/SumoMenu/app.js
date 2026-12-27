// The ctrl+s menu of the Sumo gamemode, for every player: the state of the round, your own status, the scoreboard,
// joining the next round, spectating and the rules. Lua sends everything in one 'sumoMenuState' event
// (Sumo.lua setSumoMenuSettings), again on every game state update while the menu is open. The scoreboard comes from
// the SumoScores extension in 'sumoScoreboardState', whenever the server sends new scores.
angular.module('beamng.stuff')
.directive('sumomenu', [function () {
  return {
    template: `
    <div class="sm-root">
      <style>
        .sm-root { box-sizing:border-box; width:100%; height:100%; display:flex; flex-direction:column; pointer-events:auto;
          font-family:Roboto, sans-serif; color:#fff; font-size:14px;
          background:linear-gradient(180deg, rgba(8,10,14,0.94), rgba(8,10,14,0.82)); border-top:4px solid #f5a623; }
        .sm-root * { box-sizing:border-box; }
        .sm-head { display:flex; align-items:flex-start; padding:16px 18px 10px; }
        .sm-kicker { font-size:12px; letter-spacing:3px; text-transform:uppercase; color:#f5a623; font-weight:700; }
        .sm-title { font-size:28px; font-weight:900; text-transform:uppercase; letter-spacing:1px; line-height:1.1; }
        .sm-x { margin-left:auto; background:rgba(255,255,255,0.08); border:none; color:#fff; font-size:16px; width:32px; height:32px; cursor:pointer; }
        .sm-x:hover { background:rgba(255,255,255,0.22); }
        .sm-body { flex:1 1 auto; overflow-y:auto; padding:0 18px 12px; }

        .sm-status { padding:12px 14px; background:rgba(255,255,255,0.06); border-left:4px solid #888; margin-bottom:14px; }
        .sm-status.playing { border-left-color:#4cd964; }
        .sm-status.eliminated { border-left-color:#ff4d4d; }
        .sm-status.spectator, .sm-status.countdown { border-left-color:#f5a623; }
        .sm-status-line { font-size:20px; font-weight:900; text-transform:uppercase; }
        .sm-status-sub { font-size:13px; opacity:0.8; margin-top:2px; }
        .sm-facts { display:flex; gap:8px; margin-top:10px; }
        .sm-fact { flex:1; background:rgba(0,0,0,0.3); padding:6px 8px; min-width:0; }
        .sm-fact-label { font-size:10px; letter-spacing:2px; text-transform:uppercase; opacity:0.6; }
        .sm-fact-value { font-size:17px; font-weight:800; font-variant-numeric:tabular-nums; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }

        .sm-sec { margin-bottom:14px; }
        .sm-sec-title { font-size:12px; letter-spacing:3px; text-transform:uppercase; color:#f5a623; font-weight:700; margin-bottom:6px; }

        .sm-toggle { display:flex; align-items:center; gap:12px; padding:10px 12px; background:rgba(255,255,255,0.06); cursor:pointer; margin-bottom:6px; }
        .sm-toggle:hover { background:rgba(255,255,255,0.1); }
        .sm-toggle-text { flex:1; min-width:0; }
        .sm-toggle-name { font-weight:700; }
        .sm-toggle-desc { font-size:12px; opacity:0.7; margin-top:1px; }
        .sm-switch { flex:0 0 40px; height:22px; border-radius:11px; background:rgba(255,255,255,0.2); position:relative; transition:background 0.15s; }
        .sm-switch:after { content:''; position:absolute; top:3px; left:3px; width:16px; height:16px; border-radius:50%; background:#fff; transition:left 0.15s; }
        .sm-toggle.on .sm-switch { background:#f5a623; }
        .sm-toggle.on .sm-switch:after { left:21px; }

        .sm-spec-row { display:flex; align-items:center; gap:6px; margin-bottom:6px; }
        .sm-spec-name { flex:1; text-align:center; font-size:18px; font-weight:900; text-transform:uppercase; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
        .sm-arrow { background:rgba(255,255,255,0.1); border:none; color:#fff; font-size:18px; width:36px; height:36px; cursor:pointer; }
        .sm-arrow:hover:not([disabled]) { background:rgba(255,255,255,0.25); }
        .sm-arrow[disabled] { opacity:0.3; cursor:default; }
        .sm-players { display:flex; flex-wrap:wrap; gap:4px; margin-bottom:6px; }
        .sm-player { font-size:12px; padding:4px 8px; background:rgba(255,255,255,0.12); cursor:pointer; }
        .sm-player:hover { background:rgba(255,255,255,0.25); }
        .sm-player.on { background:#f5a623; color:#111; font-weight:700; }
        .sm-button { width:100%; background:rgba(255,255,255,0.12); border:none; color:#fff; padding:8px 12px; cursor:pointer; font-size:13px; margin-bottom:6px; }
        .sm-button:hover { background:rgba(255,255,255,0.25); }
        .sm-button.main { background:#f5a623; color:#111; font-weight:800; text-transform:uppercase; letter-spacing:1px; }
        .sm-button.main:hover { background:#ffb940; }
        .sm-empty { font-size:13px; opacity:0.65; padding:8px 0; }

        .sm-rules-head { display:flex; align-items:center; cursor:pointer; }
        .sm-rules-head .sm-sec-title { margin-bottom:0; flex:1; }
        .sm-caret { color:#f5a623; font-size:12px; }
        .sm-rules { margin-top:8px; }
        .sm-rule { padding:7px 0; border-bottom:1px solid rgba(255,255,255,0.08); }
        .sm-rule:last-child { border-bottom:none; }
        .sm-rule b { display:block; font-size:13px; }
        .sm-rule span { font-size:12px; opacity:0.75; }

        .sm-prompt { padding:14px; margin-bottom:14px; background:rgba(245,166,35,0.16); border:2px solid #f5a623; }
        .sm-prompt-title { font-size:22px; font-weight:900; text-transform:uppercase; }
        .sm-prompt-text { font-size:13px; opacity:0.85; margin:4px 0 12px; }
        .sm-prompt-buttons { display:flex; gap:8px; }
        .sm-prompt-buttons .sm-button { margin-bottom:0; }

        .sm-score-head { display:flex; align-items:center; margin-bottom:6px; }
        .sm-score-head .sm-sec-title { margin-bottom:0; flex:1; }
        .sm-badge { font-size:10px; letter-spacing:1px; text-transform:uppercase; font-weight:800; padding:2px 6px; background:rgba(255,255,255,0.14); }
        .sm-badge.locked { background:#ff4d4d; }
        .sm-scores { background:rgba(255,255,255,0.04); }
        .sm-score { display:flex; align-items:center; gap:10px; padding:5px 10px; border-bottom:1px solid rgba(255,255,255,0.05); font-variant-numeric:tabular-nums; }
        .sm-score:last-child { border-bottom:none; }
        .sm-score.offline { opacity:0.5; }
        .sm-score.me { background:rgba(245,166,35,0.22); box-shadow:inset 4px 0 0 #f5a623; opacity:1; font-weight:800; }
        .sm-score-rank { flex:0 0 28px; font-weight:900; color:rgba(255,255,255,0.7); }
        .sm-score-rank.r1 { color:#ffd54a; } .sm-score-rank.r2 { color:#d6dde4; } .sm-score-rank.r3 { color:#e0975a; }
        .sm-score-name { flex:1; min-width:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
        .sm-score-points { font-weight:800; }
        .sm-score-gap { text-align:center; font-size:12px; opacity:0.5; padding:2px 0; }
        .sm-link { background:none; border:none; color:#f5a623; font-size:12px; cursor:pointer; padding:6px 0 0; }

        .sm-foot { padding:10px 18px 14px; border-top:1px solid rgba(255,255,255,0.08); }
        .sm-hint { font-size:12px; opacity:0.55; text-align:center; }
      </style>

      <div class="sm-head">
        <div>
          <div class="sm-kicker">Sumo</div>
          <div class="sm-title">Menu</div>
        </div>
        <button class="sm-x" ng-click="close()" title="Close (ctrl+s)">&#x2715;</button>
      </div>

      <div class="sm-body">
        <!-- Shown once to players that just joined the server -->
        <div class="sm-prompt" ng-if="s.joinPrompt">
          <div class="sm-prompt-title">Want to play?</div>
          <div class="sm-prompt-text">{{ promptText() }}</div>
          <div class="sm-prompt-buttons">
            <button class="sm-button main" ng-click="answerPrompt(true)">Join next round</button>
            <button class="sm-button" ng-click="answerPrompt(false)">Just watch</button>
          </div>
        </div>

        <!-- Round and your status -->
        <div class="sm-status" ng-class="statusClass()">
          <div class="sm-status-line">{{ statusLine() }}</div>
          <div class="sm-status-sub">{{ statusSub() }}</div>
          <div class="sm-facts" ng-if="s.gameRunning">
            <div class="sm-fact">
              <div class="sm-fact-label">Arena</div>
              <div class="sm-fact-value">{{ s.arenaName || s.arena || '-' }}</div>
            </div>
            <div class="sm-fact">
              <div class="sm-fact-label">{{ s.countdown ? 'Starts in' : 'Time left' }}</div>
              <div class="sm-fact-value">{{ s.countdown ? s.countdown + 's' : (s.timeLeft != null ? clock(s.timeLeft) : '-') }}</div>
            </div>
            <div class="sm-fact">
              <div class="sm-fact-label">Alive</div>
              <div class="sm-fact-value">{{ s.aliveCount }} / {{ s.total }}</div>
            </div>
          </div>
        </div>

        <!-- Joining -->
        <div class="sm-sec" ng-if="!s.pickToJoin">
          <div class="sm-sec-title">Playing</div>
          <div class="sm-toggle" ng-class="{on: s.joinNextRound}" ng-click="toggleJoinNextRound()">
            <div class="sm-toggle-text">
              <div class="sm-toggle-name">Join next round</div>
              <div class="sm-toggle-desc">{{ joinDesc() }}</div>
            </div>
            <div class="sm-switch"></div>
          </div>
        </div>

        <!-- Scoreboard -->
        <div class="sm-sec">
          <div class="sm-score-head">
            <div class="sm-sec-title">Scoreboard</div>
            <span class="sm-badge locked" ng-if="board.locked" title="An admin locked the scores, rounds don't change them">Locked</span>
            <span class="sm-badge" ng-if="!board.locked && !board.scoring">Scoring off</span>
          </div>
          <div class="sm-empty" ng-if="!board.loaded">Loading the scores...</div>
          <div class="sm-empty" ng-if="board.loaded && !board.rows.length">No scores yet.</div>
          <div class="sm-scores" ng-if="board.rows.length">
            <div ng-repeat="row in shownScores() track by $index">
              <div class="sm-score-gap" ng-if="row.gap">&middot;&middot;&middot;</div>
              <div class="sm-score" ng-if="!row.gap" ng-class="{me: row.me, offline: !row.online}">
                <span class="sm-score-rank" ng-class="'r' + row.rank">{{ row.rank }}</span>
                <span class="sm-score-name">{{ row.name }}{{ row.me ? ' (you)' : '' }}</span>
                <span class="sm-score-points">{{ row.score }}</span>
              </div>
            </div>
          </div>
          <button class="sm-link" ng-if="board.rows.length > SCORES_SHOWN" ng-click="ui.allScores = !ui.allScores">
            {{ ui.allScores ? 'Show the top ' + SCORES_SHOWN : 'Show all ' + board.rows.length }}
          </button>
        </div>

        <!-- Spectating -->
        <div class="sm-sec">
          <div class="sm-sec-title">Spectate</div>
          <div ng-if="canSpectate()">
            <div class="sm-spec-row">
              <button class="sm-arrow" ng-disabled="!s.alive.length" ng-click="cycle(-1)">&#x276E;</button>
              <div class="sm-spec-name">{{ s.target || 'Free camera' }}</div>
              <button class="sm-arrow" ng-disabled="!s.alive.length" ng-click="cycle(1)">&#x276F;</button>
            </div>
            <div class="sm-players" ng-if="s.alive.length">
              <span class="sm-player" ng-repeat="name in s.alive" ng-class="{on: name === s.target}" ng-click="spectate(name)">{{ name }}</span>
            </div>
            <div class="sm-empty" ng-if="!s.alive.length">Nobody is left to spectate.</div>
            <button class="sm-button" ng-if="s.target" ng-click="freeCam()">Back to free camera</button>
          </div>
          <div class="sm-empty" ng-if="!canSpectate()">{{ spectateUnavailable() }}</div>
          <div class="sm-toggle" ng-class="{on: s.autoSpectate}" ng-click="toggleAutoSpectate()">
            <div class="sm-toggle-text">
              <div class="sm-toggle-name">Auto spectate</div>
              <div class="sm-toggle-desc">Follow a player that is still alive a few seconds after you are eliminated.</div>
            </div>
            <div class="sm-switch"></div>
          </div>
        </div>

        <!-- Rules -->
        <div class="sm-sec">
          <div class="sm-rules-head" ng-click="ui.rules = !ui.rules">
            <div class="sm-sec-title">How to play</div>
            <span class="sm-caret" ng-if="ui.rules">&#x25B2;</span>
            <span class="sm-caret" ng-if="!ui.rules">&#x25BC;</span>
          </div>
          <div class="sm-rules" ng-if="ui.rules">
            <div class="sm-rule"><b>Join</b><span ng-if="!s.pickToJoin">Spawn any car to join. If a round is already running, turn on Join next round to spawn automatically when it ends.</span><span ng-if="s.pickToJoin">Pick a car when the selection opens before a round. If you don't pick, you get a random car when you already have a car, otherwise you sit that round out.</span></div>
            <div class="sm-rule"><b>Stay in the safezone</b><span>Every {{ s.safezoneLength || 30 }} seconds a new, smaller safezone appears. Still outside it when the timer runs out? You explode.</span></div>
            <div class="sm-rule"><b>Resetting</b><span>After surviving a safezone, hold the reset in place button until the bar fills to reset your car. Once eliminated you can't reset until the round ends.</span></div>
            <div class="sm-rule"><b>Winning</b><span>Be the last one standing, or survive until the round ends after {{ clock(s.roundLength || 300) }}.</span></div>
            <div class="sm-rule"><b>Scoring</b><span>1 point for every safezone you survive. Winners get bonus points equal to the zones they survived.</span></div>
          </div>
        </div>
      </div>

      <div class="sm-foot">
        <button class="sm-button main" ng-if="s.admin" ng-click="openAdmin()">Admin menu</button>
        <div class="sm-hint">Press ctrl+s to close{{ s.admin ? ', ctrl+shift+s for the admin menu' : '' }}</div>
      </div>
    </div>
    `,
    restrict: 'E',
    link: function (scope) {
      scope.ui = {rules: false, allScores: false};
      scope.board = {loaded: false, rows: []};
      scope.SCORES_SHOWN = 10;
      scope.s = {joinNextRound: false, autoSpectate: true, alive: [], status: 'idle'};

      function asArray(value) { // empty Lua tables can arrive as {}
        if (Array.isArray(value)) return value;
        return value && typeof value === 'object' ? Object.values(value) : [];
      }

      function luaString(text) {
        return '"' + String(text).replace(/\\/g, '\\\\').replace(/"/g, '\\"') + '"';
      }

      scope.$on('sumoMenuState', function (_, data) {
        scope.$evalAsync(function () {
          data = data || {};
          data.alive = asArray(data.alive);
          if (data.joinPrompt && !scope.s.joinPrompt) scope.ui.rules = true; // new players see the rules right away
          scope.s = data;
        });
      });

      scope.$on('sumoScoreboardState', function (_, data) {
        scope.$evalAsync(function () {
          data = data || {};
          data.rows = asArray(data.rows);
          scope.board = data;
        });
      });

      // The top SCORES_SHOWN, and your own row below them when you are further down (or everything, after "Show all")
      const GAP = {gap: true}; // always the same object, a new one in every digest would never settle
      scope.shownScores = function () {
        const rows = scope.board.rows;
        if (scope.ui.allScores || rows.length <= scope.SCORES_SHOWN) return rows;
        const shown = rows.slice(0, scope.SCORES_SHOWN);
        const mine = rows.findIndex(function (row) { return row.me; });
        if (mine >= scope.SCORES_SHOWN) {
          if (mine > scope.SCORES_SHOWN) shown.push(GAP);
          shown.push(rows[mine]);
        }
        return shown;
      };

      scope.clock = function (seconds) {
        seconds = Math.max(0, Math.round(seconds || 0));
        const m = Math.floor(seconds / 60), s = seconds % 60;
        return m + ':' + (s < 10 ? '0' : '') + s;
      };

      scope.statusClass = function () {
        if (scope.s.gameRunning && scope.s.countdown) return 'countdown';
        return scope.s.status;
      };

      scope.statusLine = function () {
        const s = scope.s;
        if (!s.gameRunning) {
          if (s.stage === 'arenaVote') return 'Arena vote';
          if (s.stage === 'vehicleSelect') return 'Choosing vehicles';
          return 'No round running';
        }
        if (s.gameEnding) return 'Round over';
        if (s.status === 'playing') return s.countdown ? 'Get ready' : "You're in";
        if (s.status === 'eliminated') return 'Eliminated';
        return 'Round in progress';
      };

      scope.statusSub = function () {
        const s = scope.s;
        if (!s.gameRunning) {
          if (s.stage === 'vehicleSelect' && s.pickToJoin) return 'Close this menu to pick a car. If you already have one, you get a random car without a pick.';
          if (s.stage === 'arenaVote' || s.stage === 'vehicleSelect') return 'The next round is about to start.';
          if (s.pickToJoin) return 'Spawn a car now or pick one before the next round to join.';
          return s.joinNextRound ? "You'll join the next round." : 'Spawn a car or turn on Join next round to play.';
        }
        if (s.status === 'playing') return 'Stay inside the safezone and push the others out.';
        if (s.status === 'eliminated') return 'You can spectate the others until the round ends.';
        if (s.pickToJoin) return "You're not in this round. Pick a car before the next one to join.";
        return s.joinNextRound ? "You're signed up for the next round." : "You're not in this round.";
      };

      scope.joinDesc = function () {
        if (scope.s.status === 'playing') return "You're already in this round.";
        return 'Spawn automatically when the next round starts.';
      };

      scope.canSpectate = function () {
        const s = scope.s;
        return s.gameRunning && !s.countdown && s.status !== 'playing';
      };

      scope.spectateUnavailable = function () {
        const s = scope.s;
        if (!s.gameRunning) return 'You can spectate once a round is running.';
        if (s.countdown) return 'You can spectate once the round has started.';
        return "You can't spectate while you're still in the round.";
      };

      scope.promptText = function () {
        const s = scope.s;
        if (s.gameRunning) return `A round is running on ${s.arenaName || s.arena || 'this arena'} right now. Sign up and you'll spawn automatically when the next one starts.`;
        return "Sign up and you'll spawn automatically when the next round starts. You can change this any time with ctrl+s.";
      };

      scope.answerPrompt = function (join) {
        scope.s.joinPrompt = false;
        bngApi.engineLua(`extensions.Sumo.sumoAnswerJoinPrompt(${join ? 'true' : 'false'})`);
      };

      scope.toggleJoinNextRound = function () {
        scope.s.joinNextRound = !scope.s.joinNextRound;
        bngApi.engineLua(`extensions.Sumo.setJoinNextRound(${scope.s.joinNextRound})`);
      };

      scope.toggleAutoSpectate = function () {
        scope.s.autoSpectate = !scope.s.autoSpectate;
        bngApi.engineLua(`extensions.Sumo.setAutoSpectate(${scope.s.autoSpectate})`);
      };

      scope.cycle = function (direction) {
        bngApi.engineLua(`extensions.Sumo.sumoSpectateCycle(${direction > 0 ? 1 : -1})`);
      };

      scope.spectate = function (name) {
        bngApi.engineLua(`extensions.Sumo.spectatePlayer(${luaString(name)})`);
      };

      scope.freeCam = function () {
        bngApi.engineLua('extensions.Sumo.sumoStopSpectating()');
      };

      scope.openAdmin = function () {
        bngApi.engineLua('extensions.Sumo.sumoMenuOpenAdmin()');
      };

      scope.close = function () {
        bngApi.engineLua('extensions.Sumo.closeSumoMenu()');
      };

      bngApi.engineLua('extensions.Sumo.getSumoMenuState()');
      bngApi.engineLua('if extensions.SumoScores then extensions.SumoScores.requestState() end');
    }
  };
}]);
