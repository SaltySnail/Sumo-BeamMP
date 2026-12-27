# Sumo-BeamMP
Sumo gamemode from GTA V in BeamMP. This can be played on any level.

 The gamemode teleports you to the arena. Once there you will see a glowing blue dome, which is the safe zone. Whenever the circle at the top is full (after 30 seconds, unless the arena has its own time) all cars outside the safezone will explode. If you fall off the arena you will also explode. Last car alive wins!

Available Commands:
  - `/sumo help`
  - `/sumo start`
  - `/sumo stop`
  - `/sumo list arenas`
  - `/sumo arena Containers` (Containers can be any arena listed by `/sumo list arenas`)
  - `/sumo arena random` (back to a random arena each round)
  - `/sumo vehicle select true/false` (with random vehicles: players pick a car before each round. Without a pick, players that already have a car get a random one and the others sit out)
  - `/sumo arena vote true/false`
  - `/sumo scores lock` / `/sumo scores unlock` (when an event is over: rounds no longer change the total scores)
  - `/sumo carstats` / `/sumo carstats Mini Class` / `/sumo carstats reset`
  - `/sumo safezone time Containers 45` (seconds per safezone on that arena, 10 to 120)
  - `/sumo disable arena Containers` / `/sumo enable arena Containers` / `/sumo enable all arenas`
  - `/sumo disable class Low End` / `/sumo enable class Low End`
  - `/sumo test` / `/sumo test 10` (seconds per car) / `/sumo stop test`
  - `/sumo referee` (what the referee found this round, also `sumo referee` in the server console, next to `kick <name>`)

Arena pictures:
  - The arena vote shows a picture of each arena. In the admin menu, go to Arena editor > Pictures and click "Take pictures of all arenas", your game does the rest.
  - Cars near the arena are moved up in the air while its picture is taken and put back afterwards.
  - Saving an arena in the arena editor takes its picture again.
  - Pictures are stored on the server as `Data/arenas/<arena>/picture.jpg`. You can also put your own JPG there (at most 400 KB) and use `/sumo reload arenas`.

Car pictures:
  - The vehicle selection shows a picture of each class car. In the admin menu, go to Classes > Car pictures: "Take missing" only takes the ones that aren't there yet, "Retake all" replaces every picture so they all have the same look.
  - Adding a car to a class or overwriting one takes its picture.
  - Pictures are stored next to the config, `Data/vehicles/bx/Holiday.pc` has `Holiday.jpg`. Your own JPGs work too (at most 400 KB), use `/sumo reload arenas` after changing them. The first picture that gets replaced is kept as `.jpg.bak`.

Meme Pack (class `Meme Pack`, see [docs/meme-pack-balance.md](docs/meme-pack-balance.md)):
  - Four cars with meme liveries and silly boosts, on the normal boost key and gauge: Sneezy Bello (Turbo Sneeze, a forward kick), Boing Pigeon (Giant Boing, jumps over a push), Honk Lord (Horn of Doom, shoves every car close by) and Absolute Chonk (Belly Flop, hops and the landing shoves).
  - Everyone sees a label and hears the boost. A shove moves light cars further than heavy ones. Only Meme Pack cars can shove during a round.
  - `deploy.ps1` never changes the `allowedConfigs.json` of an existing server: copy its `Meme Pack` entry by hand. The configs and pictures in `Data/vehicles/{autobello,pigeon,fullsize,van}/` are only copied when the server doesn't have them yet.

Superhero Pack (class `Superhero Pack`, see [docs/superhero-pack-balance.md](docs/superhero-pack-balance.md)):
  - Five made-up heroes on cars of the same weight and power, all four-wheel drive, each with one power on the boost key that refills itself in 8 s (the first after 5 s): Captain Hurry (Hurry Up, a dash forward), Boulder Dad (Ground Pound, hops and the landing shoves every car close by), Professor Rivet (Coil Blast, shoves the cars in front), Inspector Midnight (Grapple Line, pulls the cars in front in) and Gale Warning (Updraft, throws every car close by up and away).
  - In reverse a power that aims goes out the back. Only Superhero Pack cars can shove or pull with these powers during a round.
  - `deploy.ps1` never changes the `allowedConfigs.json` of an existing server: copy its `Superhero Pack` entry by hand. The configs and pictures in `Data/vehicles/{etkc,etk800,vivace}/hero_*` are only copied when the server doesn't have them yet.

## Installing on a server
The client mod comes as several zips, each under 100 MB so they fit hosting panels with an upload limit:
  - `SumoGamemode.zip`: the code, menus, sounds and cars. Every release changes it.
  - `SumoAssets_<Pack>.zip`: the arena models and textures (Classic, Christmas, Halloween, Spring, Sky, Moving, and Materials for textures several packs share). They change only when their arenas do.

Upload **all** of them to the server's `Resources/Client` folder, next to each other, and the `Server/Sumo` folder to `Resources/Server`. A pack that is missing leaves its arenas without models. When updating, you only need to upload the zips whose size or date changed. Older releases had one big `SumoGamemode.zip`: the new one of the same name replaces it, so nothing loads twice.

Building: `python tools/build_packs.py` (or the "Compress Release" VS Code task, or `deploy.ps1`) writes the zips to `export/Client`. It only rebuilds packs whose files changed, and gives the same zip for the same files, so players' launchers don't download an unchanged pack again. Which folder goes in which pack is set in [tools/assetPacks.json](tools/assetPacks.json); a new themed art folder needs an entry there. `python tests/assetPacks_test.py` fails when a zip is 100 MB or more or when an asset an arena uses is in no zip, and `python tools/build_packs.py --unused` lists models and textures nothing uses.

## Tests in the admin menu
The **Tests** tab of the admin menu (ctrl+shift+s) checks arenas and cars in the game, for example by putting every car on every spawn. The results are also saved to `testResults.json` in the server's Data folder.

To add a test, add an entry to [Server/Sumo/SumoTests.lua](Server/Sumo/SumoTests.lua). It shows up in the tab by itself:

```lua
{
	id = "enoughSpawns",
	name = "Enough spawns",
	description = "Every arena has a spawn for 8 players.",
	run = function(t)
		for _, arena in ipairs(t.arenas) do
			local spawns = t.arena(arena).spawnLocations or {}
			t.check(arena, #spawns < 8 and "only has " .. #spawns .. " spawns" or nil)
		end
	end,
},
```

The top of that file lists everything a test can use. Tests that need something new from the game can add an action to `Client/lua/ge/extensions/SumoTests.lua`.

Referee (`"referee"` in `settings.json`, or the `SUMO_REFEREE` environment variable, applies without a restart):
  - `log`: the clients decide who is out, the server prints a `[referee log]` line whenever it disagrees (default). Only a player without a car is out right away, because nobody would report that
  - `enforce`: the server decides who is out from the positions of the cars, whatever the clients say
  - `off`: no checks

The referee also looks for cheats, each line once per player per round: `wrong car` / `edited` (the config differs from the one they got, enforce refuses a different model or var and explodes an edit), `too fast`, `endless boost`, `drove through` (from the positions and velocities), `ghost` and `big car` (from what other players' clients see). Those last five are only logged, also in enforce mode. Normal top speeds, boosts and car sizes are learned per class in `Data/refereeStats.json`.
