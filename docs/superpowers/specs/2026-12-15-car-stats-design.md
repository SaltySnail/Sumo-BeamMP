# Car analytics: which car does best in sumo

## Intent
Track how each car config performs across rounds, persisted like player scores, so the
server owner can see which configs in `allowedConfigs.json` are over- or under-powered
within their class (balancing).

## Goals
- Per config (path, e.g. `vehicles/covet/EVENTS_Covet_Sumo.pc`), grouped by class:
  rounds played, wins, win rate, average round points, average survival seconds.
- Running total that survives server restarts: `Server/Sumo/Data/carStats.json`.
- `/sumo carstats [class]`: top configs in chat, ranked by win rate, needing a minimum
  number of rounds (5) to rank above configs with fewer rounds.
- `/sumo carstats reset`: wipe the stats.
- After each round's scores: one chat line naming the best car of the round.

## Non-goals
- Own-car rounds (`randomVehicles` off): not tracked, only random-vehicle rounds count.
- DB storage: file only, even when `SUMO_USE_DB` is set.
- Client UI: chat output only.

## Approaches
1. **Server-only, record at round end (picked).** Store config path + class on the player
   at setup, record death time in `onSumoPlayerExplode`, update `carStats.json` in
   `sumoGameEnd`. Smallest change, uses data the server already has.
2. Client reports car + events. More data, but needs client changes and trust in clients.
3. Separate log of every round, aggregated on demand. Richer history, but a growing file
   for no current need.

## Details
- Rounds ended `manual` are not counted (no one competed).
- Survival seconds: time of death (`gameState.time`) or round end time if alive.
- Round points: `roundScore` before it is reset; win: `isRoundWinner`.
- Records only when the scoring system is on is NOT required: stats are recorded
  regardless of `scoringSystem`, points are just 0 when it is off.
