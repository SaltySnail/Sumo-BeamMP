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
  - `/sumo carstats` / `/sumo carstats Mini Class` / `/sumo carstats reset`
  - `/sumo disable arena Containers` / `/sumo enable arena Containers` / `/sumo enable all arenas` (disabled arenas are skipped by random picks and arena votes)
  - `/sumo disable class Low End` / `/sumo enable class Low End` (disabled classes are skipped by random class picks)

Disabled arenas and classes are saved in `Server/Sumo/Data/disabled.json` and can also be toggled in the admin menu (ctrl+shift+s).

## Car stats

With random vehicles on, every finished round adds to `Server/Sumo/Data/carStats.json`: per class and car config, the rounds played, wins, round points and seconds survived. After each round's scores, chat names the best car of that round. `/sumo carstats` lists the top 5 configs of the current class (or of another class by name) by win rate; a config needs 5 rounds before it can rank above configs with fewer. Rounds stopped with `/sumo stop`, and rounds where only one car was left in play, don't count. Anyone can view the stats; `/sumo carstats reset` is admin-only. Run the stats tests with `lua tests/carStats_test.lua` from the repository root.
