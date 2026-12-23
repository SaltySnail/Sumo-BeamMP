# Sumo-BeamMP
Sumo gamemode from GTA V in BeamMP. This can be played on any level.

 The gamemode teleports you to the arena. Once there you will see a blue marker, which is the safe zone. Whenever 30 seconds pass all cars outside the safezone will explode. If you fall off the arena you will also explode. Last car alive wins!

Available Commands:
  - `/sumo help`
  - `/sumo start`
  - `/sumo stop`
  - `/sumo list arenas`
  - `/sumo arena Containers` (Containers can be any arena listed by `/sumo list arenas`)
  - `/sumo vehicle select true/false` (with random vehicles: players pick a car before each round. Without a pick, players that already have a car get a random one and the others sit out)
  - `/sumo arena vote true/false`
  - `/sumo carstats` / `/sumo carstats Mini Class` / `/sumo carstats reset`
  - `/sumo disable arena Containers` / `/sumo enable arena Containers` / `/sumo enable all arenas`
  - `/sumo disable class Low End` / `/sumo enable class Low End`

Referee (`"referee"` in `settings.json`, or the `SUMO_REFEREE` environment variable, applies without a restart):
  - `log`: the clients decide who is out, the server prints a `[referee log]` line whenever it disagrees (default)
  - `enforce`: the server decides who is out from the positions of the cars, whatever the clients say
  - `off`: no checks
