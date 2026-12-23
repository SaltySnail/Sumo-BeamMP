# Sumo-BeamMP
Sumo gamemode from GTA V in BeamMP. This can be played on any level.

 The gamemode teleports you to the arena. Once there you will see a blue marker, which is the safe zone. Whenever the circle at the top is full (after 30 seconds, unless the arena has its own time) all cars outside the safezone will explode. If you fall off the arena you will also explode. Last car alive wins!

Available Commands:
  - `/sumo help`
  - `/sumo start`
  - `/sumo stop`
  - `/sumo list arenas`
  - `/sumo arena Containers` (Containers can be any arena listed by `/sumo list arenas`)
  - `/sumo vehicle select true/false`
  - `/sumo arena vote true/false`
  - `/sumo carstats` / `/sumo carstats Mini Class` / `/sumo carstats reset`
  - `/sumo safezone time Containers 45` (seconds per safezone on that arena, 10 to 120)
  - `/sumo disable arena Containers` / `/sumo enable arena Containers` / `/sumo enable all arenas`
  - `/sumo disable class Low End` / `/sumo enable class Low End`

Referee (`"referee"` in `settings.json`, or the `SUMO_REFEREE` environment variable, applies without a restart):
  - `log`: the clients decide who is out, the server prints a `[referee log]` line whenever it disagrees (default)
  - `enforce`: the server decides who is out from the positions of the cars, whatever the clients say
  - `off`: no checks
