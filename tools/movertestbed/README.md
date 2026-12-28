# Testing arenas with moving parts

`MoverTestbed` is an arena with one part of every type in its own zone (`build_parts.py`, `build_arena.py`,
`tests/movertestbed_test.lua`). `run-test.ps1` checks any arena with moving parts in the game:

```powershell
pwsh -File tools/movertestbed/run-test.ps1 -Arena MoverTestbed
```

It needs the local test server running a build with the moving parts and the arena's props (`deploy.ps1`), and two Sumo
bots from `second-client` whose `autoJoin.lua` has the `lua` control command (it starts missing bots with `sumo-bots.ps1`,
`-RestartBots` restarts old ones). It waits until no round runs, copies the arena into the server's Data folder (backup in
`SumoBackups\movertest-<time>`), makes the first bot an admin for the test, plays one round with the bots standing still
and puts everything back. Prints a PASS/FAIL line per check and keeps the samples and logs in `%TEMP%\movertest`.

The checks (`check.lua`, tested by `tests/moverCheck_test.lua`):

- every part of `moving.json` spawns, BeamMP doesn't know it, and the bot got the round's start time
- each part's state follows `sumoMoverPath.lua` at its clock, and its nodes are where that state puts them
- a test car per part gets knocked, lifted, carried, turned or tilted (see below)
- the parts never show up as players: round players, spectate list, new names in `scores.json`
- `Server.log`: no part arrived as a car, `moving.json` was used, no referee finding of impossible movement
- no `GameEngineLua:Exception` in the bots' `beamng.log`
- the parts and test cars are gone after the round

## Test cars: `spots/<arena>.json`

Without a file there is a car on every lift and one in front of every arm. For other parts, add a file:

```json
{"cars": [{"part": 3, "position": [-90.5, 120.0, 435.6], "heading": 90, "expect": "carried", "amount": 3}]}
```

`part` is the number in `moving.json`, `position` the car's middle 0.5 m above what it stands on, with the parts at their
start. `expect`: `knocked` or `carried` (moves that many m), `lifted` or `tilted` (goes up and down that many m) or
`turned` (that many degrees). It has to happen before the first safezone ends, when the standing bots lose the round.
The cars are etk800s that only exist in the bot's game.
