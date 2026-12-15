# Sumo-BeamMP
Sumo gamemode from GTA V in BeamMP. This can be played on any level.

 The gamemode teleports you to the arena. Once there you will see a blue marker, which is the safe zone. Whenever 30 seconds pass all cars outside the safezone will explode. If you fall off the arena you will also explode. Last car alive wins!

Available Commands:
  - `/sumo help`
  - `/sumo start`
  - `/sumo stop`
  - `/sumo list arenas`
  - `/sumo arena Containers` (Containers can be any arena listed by `/sumo list arenas`)
  - `/sumo vehicle select true/false`
  - `/sumo arena vote true/false`

## Stage screens

The `Sumo Stages` UI app shows a screen for each stage of the gamemode:

- **Arena vote**: in auto mode (`autoStart`) with `arenaVoting` on, players vote between up to `arenaVoteOptions` random arenas while the next round is counting down. Ties and no votes are decided randomly.
- **Vehicle selection**: with `randomVehicles` and `vehicleSelection` on, the round's random class is shown before the round, and every player picks one of its vehicles within `vehicleSelectionTime` seconds (players that don't pick get a random one). When everyone has picked, the round starts after 3 seconds.
- **Spectator bar**: during a round, eliminated players and players who aren't in the round can switch between the alive players, use a free camera and sign up for the next round.

The vote and the vehicle selection use their own `sumostage` app layout; the spectator bar is part of the `sumo` layout. The server sends the stage with `setSumoStage` / `updateSumoStage` (`idle`, `arenaVote`, `vehicleSelect`, `round`). To add a new screen, such as a team selection, send a new stage from the server and add a screen for it in `Client/ui/modules/apps/SumoStages/app.js`.

## Editing arenas live

All level data lives on the server, so arenas can be changed without rebuilding or redistributing the client mod:

- Goals and spawns: `Server/Sumo/Data/arenas.json`
- Obstacles: `Server/Sumo/Data/arenas/<Arena>/obstacles.prefab.json` (BeamNG prefab format, one object per line)

To edit obstacles in game (requires `blockEditor` to be `false`):

1. `/sumo arena <Arena>` and then `/sumo edit` to show the arena.
2. Open the World Editor, unpack the `sumoObstacles_<Arena>` prefab and move, add or delete objects inside the unpacked group.
3. `/sumo save obstacles` saves the group to the server (the previous version is kept as `obstacles.prefab.json.bak`) and replaces the arena for every player that is currently showing it.

For a brand new arena, put the obstacles in a SimGroup called `SumoObstacles` and run `/sumo save obstacles <NewArena>`; use `/sumo create goal`, `/sumo create spawn` and `/sumo save as <NewArena>` for its goals and spawns. After editing the files on the server by hand, `/sumo reload arenas` sends them to everyone.

`deploy.ps1` keeps the server's `arenas.json`, `arenas/` folder and `scores.json` when they already exist, so live edits survive a redeploy (pass `-OverwriteArenas` to replace them with the repo's versions). Run `copyArenasFromServer.ps1` to copy live arena edits back into the repo for committing.

Only players listed in `arenaEditors` in `Server/Sumo/Data/settings.json` can save arenas. When the list is empty, anyone can.

## Local two-client testing

Run `powershell -NoProfile -File .\spawn-second-client.ps1` to start an isolated
BeamMP launcher and BeamNG instance, join the local server as `SumoTest2`, and
spawn a test vehicle. The second game uses BeamNG's `-headless` mode; pass
`-Visible` when a diagnostic window is needed.

Use `-NoAutoJoin` to launch without connecting, or `-NoSpawn` to join without
spawning a vehicle. The launcher port and MCP port default to `4446` and
`29294`, respectively, so the primary client can continue using `4444` and
`29292`. Run with `-Preflight` to validate paths, ports, the server name, and
the installed BeamMP archive without starting or modifying a game instance.
