# Sumo-BeamMP
Sumo gamemode from GTA V in BeamMP. This can be played on any level.

The gamemode teleports you to the arena. Once there you will see a glowing blue dome, which is the safe zone. Whenever the circle at the top of your screen is full (30 to 90 seconds, depending on the arena) all cars outside the safe zone will explode. If you fall off the arena you will also explode. Last car alive wins!

## Installing on a server
  - Put **every** zip from the release's `Client` folder in the server's `Resources/Client` folder. If one is missing, some arenas have no models.
  - Put the `Server/Sumo` folder in `Resources/Server`.
  - Add your player name to `admins` in `Resources/Server/Sumo/Data/settings.json`. The other settings are in there too.

When updating, keep the files in `Data` that you changed on the server. See the [release notes](docs/release-notes.md).

To build the zips yourself, run `python tools/build_packs.py`. They end up in `export/Client`.

## Playing
Press `ctrl+s` for the Sumo menu, where you can see how to join, the scores and your settings. Admins press `ctrl+shift+s` for the admin menu, which can also edit arenas and cars and test them.

Admins can also record staged scenes with cars that drive themselves, for pictures and clips of an event: press `ctrl+shift+e`, see [docs/scene-recorder.md](docs/scene-recorder.md).

There are also chat commands, mostly for admins:
  - `/sumo help` (lists the commands)
  - `/sumo start` / `/sumo stop`
  - `/sumo list arenas`
  - `/sumo arena Containers` (any arena from the list) / `/sumo arena random`
