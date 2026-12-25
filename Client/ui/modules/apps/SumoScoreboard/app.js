// Scoreboard of the Sumo gamemode, shown at the end of a round: the winner(s), and everyone's points this round and in total.
// Sumo.lua (onSumoShowScoreboard) sends 'scoreboardSpawn' and 'scoreboardSetScores'.
angular.module('beamng.apps')
.directive('sumoscoreboard', [function () {
  return {
    template: `
    <div class="ssb-root">
      <style>
        .ssb-root { position:absolute; top:0; left:0; width:100%; height:100%; pointer-events:none;
          display:flex; align-items:center; justify-content:center; font-family:Roboto, sans-serif; color:#fff; }
        .ssb-root * { box-sizing:border-box; }
        .ssb-panel { pointer-events:auto; width:100%; max-height:100%; display:flex; flex-direction:column; padding:20px 24px;
          background:linear-gradient(180deg, rgba(8,10,14,0.92), rgba(8,10,14,0.78)); border-top:4px solid #f5a623; }
        .ssb-best { margin-top:12px; font-size:15px; color:#ddd; }
        .ssb-locked { margin-top:12px; font-size:15px; font-weight:700; color:#f5a623; }
        .ssb-kicker { font-size:14px; letter-spacing:3px; text-transform:uppercase; color:#f5a623; font-weight:700; }
        .ssb-title { font-size:36px; font-weight:900; text-transform:uppercase; letter-spacing:1px; line-height:1.1;
          flex:0 0 auto; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
        .ssb-list { flex:0 1 auto; min-height:0; overflow-y:auto; }
        .ssb-row { display:flex; align-items:center; gap:12px; padding:9px 14px; margin-bottom:4px;
          background:rgba(255,255,255,0.06); border-left:4px solid transparent; }
        .ssb-row.ssb-won { background:rgba(245,166,35,0.16); border-left-color:#f5a623; }
        .ssb-cols { flex:0 0 auto; margin-top:14px; padding-top:0; padding-bottom:6px; background:none;
          font-size:11px; letter-spacing:2px; text-transform:uppercase; }
        .ssb-cols > div { opacity:0.6; }
        .ssb-rank { flex:0 0 30px; font-size:20px; font-weight:900; font-variant-numeric:tabular-nums; color:rgba(255,255,255,0.45); }
        .ssb-rank1 { color:#ffd24a; }
        .ssb-rank2 { color:#d3dae3; }
        .ssb-rank3 { color:#d98e52; }
        .ssb-player { flex:1; min-width:0; display:flex; align-items:center; gap:10px; }
        .ssb-name { font-size:18px; font-weight:700; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
        .ssb-badge { flex:0 0 auto; background:#f5a623; color:#111; font-size:11px; font-weight:900; letter-spacing:1px;
          padding:3px 7px; text-transform:uppercase; }
        .ssb-num { flex:0 0 76px; text-align:right; font-variant-numeric:tabular-nums; }
        .ssb-round { font-size:16px; font-weight:700; opacity:0.45; }
        .ssb-round.ssb-scored { color:#4cd964; opacity:1; }
        .ssb-total { font-size:22px; font-weight:900; }
        .ssb-team { padding:7px 14px; margin:10px 0 4px; font-size:16px; font-weight:900; text-transform:uppercase; letter-spacing:1px; }
      </style>

      <div class="ssb-panel" ng-if="visible">
        <div class="ssb-kicker">Round over</div>
        <div class="ssb-title">{{ title() }}</div>

        <!-- Individual players -->
        <div class="ssb-row ssb-cols" ng-if="!teams.length">
          <div class="ssb-rank">#</div>
          <div class="ssb-player">Player</div>
          <div class="ssb-num">Round</div>
          <div class="ssb-num">Total</div>
        </div>
        <div class="ssb-list" ng-if="!teams.length">
          <div class="ssb-row" ng-repeat="player in players | orderBy:['-totalScore', '-roundScore', 'name']" ng-class="{'ssb-won': player.isRoundWinner}">
            <div class="ssb-rank" ng-class="'ssb-rank' + rank(player)">{{ rank(player) }}</div>
            <div class="ssb-player">
              <span class="ssb-name">{{ player.name }}</span>
              <span class="ssb-badge" ng-if="player.isRoundWinner">Winner</span>
            </div>
            <div class="ssb-num ssb-round" ng-class="{'ssb-scored': player.roundScore > 0}">{{ player.roundScore > 0 ? '+' : '' }}{{ player.roundScore || 0 }}</div>
            <div class="ssb-num ssb-total">{{ player.totalScore || 0 }}</div>
          </div>
        </div>

        <!-- Teams -->
        <div class="ssb-list" ng-if="teams.length">
          <div ng-repeat="team in teams">
            <div class="ssb-team" ng-style="{background: team.color}">{{ team.name }}</div>
            <div class="ssb-row" ng-repeat="p in team.players" ng-class="{'ssb-won': p.name === winner}">
              <div class="ssb-player">
                <span class="ssb-name">{{ p.name }}</span>
                <span class="ssb-badge" ng-if="p.name === winner">Winner</span>
              </div>
              <div class="ssb-num ssb-total">{{ p.score }}</div>
            </div>
          </div>
        </div>
        <div class="ssb-locked" ng-if="scoresLocked">Scores locked: this round doesn't change the totals</div>
        <div class="ssb-best" ng-if="bestCar">Best car this round: <b>{{ bestCar }}</b></div>
      </div>
    </div>
    `,
    replace: true,
    restrict: 'EA',
    link: function (scope) {
      scope.visible = false;
      scope.players = [];
      scope.teams = [];
      scope.winner = null;
      scope.bestCar = null;
      scope.scoresLocked = false; // the event is over, rounds don't change the totals

      scope.title = function () {
        if (scope.winner) return scope.winner + ' wins';
        const winners = scope.players.filter(p => p.isRoundWinner);
        if (winners.length === 1) return winners[0].name + ' wins';
        if (winners.length > 1) return winners.length + ' winners';
        return 'Scoreboard';
      };

      // Position by total score, players with the same total share it
      scope.rank = function (player) {
        return 1 + scope.players.filter(p => (p.totalScore || 0) > (player.totalScore || 0)).length;
      };

      scope.$on('scoreboardSpawn', function () {
        scope.visible = true;
        scope.$applyAsync();
      });

      scope.$on('scoreboardRemove', function () {
        scope.visible = false;
        scope.$applyAsync();
      });

      // Set individual player scores (clears teams)
      scope.$on('scoreboardSetScores', function (event, data) {
        scope.players = Array.isArray(data.players) ? data.players : [];
        scope.bestCar = data.bestCar || null;
        scope.scoresLocked = data.scoresLocked === true;
        scope.teams = [];
        scope.$applyAsync();
      });

      // Set team-based scores (clears individual players)
      scope.$on('scoreboardSetTeams', function (event, data) {
        /* data.teams = [ { name: string, color: string, players: [{name,score},...] }, ... ] */
        scope.teams = Array.isArray(data.teams) ? data.teams : [];
        scope.players = [];
        scope.$applyAsync();
      });

      // Select a winner by name
      scope.$on('scoreboardSelectOverallWinner', function (event, data) {
        scope.winner = data.winner || null;
        scope.$applyAsync();
      });

      scope.$on('scoreboardClear', function () {
        scope.players = [];
        scope.teams = [];
        scope.winner = null;
        scope.bestCar = null;
        scope.scoresLocked = false;
        scope.$applyAsync();
      });
    }
  };
}]);
