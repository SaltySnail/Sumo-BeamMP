// Reset prompt of the Sumo gamemode. Hidden until the player holds the reset button during a round, then shows:
//  - holding: a bar that fills while the button is held, the car is repaired when it is full
//  - blocked: the rule that stops the reset right now (inside the safezone, too fast)
//  - done:    a short confirmation after the repair
// The game engine Lua (Sumo.lua, updateResetHold) sends 'sumoResetPrompt' every frame while the button is held.
angular.module('beamng.apps')
.directive('sumoresetbar', ['$timeout', function ($timeout) {
  return {
    template: `
    <div class="srp-root">
      <style>
        .srp-root { position:absolute; top:0; left:0; width:100%; height:100%; pointer-events:none;
          display:flex; align-items:flex-end; justify-content:center; font-family:Roboto, sans-serif; color:#fff; }
        .srp-box { width:100%; max-width:440px; padding:12px 18px 14px; box-sizing:border-box; text-align:center;
          background:linear-gradient(180deg, rgba(8,10,14,0.9), rgba(8,10,14,0.72)); border-top:3px solid #f5a623; }
        .srp-box.srp-blocked { border-top-color:#ff4d4d; animation:srp-shake 0.35s; }
        .srp-box.srp-done { border-top-color:#4cd964; }
        .srp-title { font-size:22px; font-weight:900; text-transform:uppercase; letter-spacing:1px; line-height:1.15; }
        .srp-blocked .srp-title { color:#ff4d4d; }
        .srp-done .srp-title { color:#4cd964; }
        .srp-sub { font-size:14px; opacity:0.85; margin-top:4px; }
        .srp-bar { height:8px; background:rgba(255,255,255,0.14); margin-top:10px; overflow:hidden; }
        .srp-bar > div { height:100%; background:#f5a623; }
        .srp-blocked .srp-bar > div { background:#ff4d4d; transition:width 0.15s; }
        .srp-speed { font-size:28px; font-weight:900; font-variant-numeric:tabular-nums; margin-top:2px; }
        .srp-speed small { font-size:14px; font-weight:400; opacity:0.75; }
        @keyframes srp-shake { 0%,100% { transform:translateX(0); } 20%,60% { transform:translateX(-6px); } 40%,80% { transform:translateX(6px); } }
      </style>

      <div class="srp-box" ng-if="prompt.state === 'holding'">
        <div class="srp-title">Repairing… keep holding</div>
        <div class="srp-bar"><div ng-style="{width: (prompt.progress * 100) + '%'}"></div></div>
      </div>

      <div class="srp-box srp-blocked" ng-if="prompt.state === 'blocked' && prompt.reason === 'safezone'">
        <div class="srp-title">✖ Can't repair in the safezone</div>
        <div class="srp-sub">Drive out of the safezone, then hold reset again</div>
      </div>

      <div class="srp-box srp-blocked" ng-if="prompt.state === 'blocked' && prompt.reason === 'speed'">
        <div class="srp-title">✖ Too fast to repair</div>
        <div class="srp-sub">Slow down to <b>{{prompt.speedLimit}} km/h</b>, keep holding and the repair starts</div>
        <div class="srp-speed">{{prompt.speed | number:0}} <small>/ {{prompt.speedLimit}} km/h</small></div>
        <div class="srp-bar"><div ng-style="{width: speedBarWidth()}"></div></div>
      </div>

      <div class="srp-box srp-done" ng-if="prompt.state === 'done'">
        <div class="srp-title">✔ Repaired</div>
      </div>
    </div>
    `,
    replace: true,
    restrict: 'EA',
    link: function (scope) {
      scope.prompt = {state: 'hidden'};
      var doneTimer = null;

      // How far over the speed limit the player is, the bar empties as they slow down (full at 3x the limit)
      scope.speedBarWidth = function () {
        var limit = scope.prompt.speedLimit || 20;
        var over = (scope.prompt.speed - limit) / (limit * 2);
        return (Math.min(Math.max(over, 0.03), 1) * 100) + '%';
      };

      scope.$on('sumoResetPrompt', function (event, data) {
        if (!data || !data.state) return;
        var previous = scope.prompt;
        // the Lua side hides the prompt right after the repair (the bar was full), show a confirmation instead
        if (data.state === 'hidden' && previous.state === 'holding' && previous.progress >= 1) {
          data = {state: 'done'};
          if (doneTimer) $timeout.cancel(doneTimer);
          doneTimer = $timeout(function () { scope.prompt = {state: 'hidden'}; }, 1200);
        } else if (data.state === 'hidden' && previous.state === 'done') {
          return; // keep the confirmation until its timer ends
        } else if (data.state !== 'hidden' && doneTimer) {
          $timeout.cancel(doneTimer);
          doneTimer = null;
        }
        if (data.state === 'holding') data.progress = Math.min(Math.max(data.progress || 0, 0), 1);
        scope.prompt = data;
        scope.$evalAsync();
      });

      scope.$on('$destroy', function () {
        if (doneTimer) $timeout.cancel(doneTimer);
      });
    }
  };
}]);
