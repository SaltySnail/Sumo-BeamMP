# Superhero Pack: design and state (2026-12-27)

**Built, not yet tried in the game.** Cars, powers, art, sounds, the class in `allowedConfigs.json` and the tests are in;
the numbers and the evened-out Meme Pack are in `docs/superhero-pack-balance.md`. The list at the bottom is what was left
when the first part stopped; all of it is done.

## Heroes
All original: own names, colours and emblems, nothing copied from comics or films.

| key | name | car | look | power | planned numbers |
|---|---|---|---|---|---|
| hurry | Captain Hurry | etkc coupe | yellow/red, winged stopwatch | Hurry Up | dash forward, push 7.5 m/s |
| boulder | Boulder Dad | etk800 wagon | grey/orange, fist and boulder | Ground Pound | hop 4, slam 5, shove 6.2, radius 9, all round |
| rivet | Professor Rivet | etk800 sedan | copper/teal, gear and coil | Coil Blast | shove 6, radius 10, 40 degrees to each side of the nose |
| midnight | Inspector Midnight | vivace Ardente | dark blue/yellow, moon and keyhole | Grapple Line | pull 4.6, radius 14, 40 degrees to each side of the nose |
| gale | Gale Warning | vivace hatch | purple/cyan, swirl and bolt | Updraft | shove 3.6, radius 9, lift 3.5 m/s, all round |

Every boost: one charge, refills itself in 8 s, first one after 5 s (`startingPercent` 0.375, `chargePureMinSpeed` -1).
Common measure: how far it moves a 1500 kg car 4.5 m away, `v * 2 * lift / 9.81 + v^2 / 16` (a dash counts as push/2 with
4 m/s2 braking). Gives 1.76 / 1.55 / 1.69 / 1.55 / 1.49 m; target 1.6 m +-15%.

## Balance, calculated with `python tools/car_balance.py`
Target: weight within about 5%, all four wheels driven, the same tyres. `tools/superheroPack/make_configs.py` prints the full table.

| | hurry | boulder | rivet | midnight | gale | Meme Pack |
|---|---|---|---|---|---|---|
| Weight (kg) | 1547 | 1587 | 1572 | 1518 | 1574 | 720 to 2664 |
| Length (m) | 4.45 | 4.67 | 4.67 | 4.28 | 4.35 | 3.27 to 5.65 |
| Centre of gravity (m) | 0.48 | 0.53 | 0.52 | 0.51 | 0.56 | 0.44 to 0.85 |
| hp per tonne | 197 | 192 | 194 | 205 | 198 | 97 to 180 |
| Grip limit (kN) | 13.8 | 13.9 | 13.9 | 13.5 | 13.8 | 4.2 to 9.6 |
| Driven wheels | AWD | AWD | AWD | AWD | AWD | RWD |

Not calculable, to measure in the game: damage before a car stops driving, turning circle, real tyre grip, how a hit passes on.
The transfer cases must stay locked: ETK with `etk_DSE` empty, Vivace with `vivace_transfer_case_AWD_rally` and `vivace_DSE_race`.

## Left to do (done)
1. Boost code, Meme Pack behaviour unchanged: direction + cone, pull and lift in `Client/lua/controller/sumoMemeBoost.lua` and
   `Client/lua/ge/extensions/SumoMemeBoost.lua`; in `Server/Sumo/SumoMemeBoost.lua` the new labels, clamps for the new fields
   and shoves for both classes; `SumoReferee.CLASS_LIMITS["Superhero Pack"]` (planned: topSpeed 75, boostSeconds 12).
2. Part `boostfx_hero_<key>` per hero in `Client/vehicles/<model>/heroboostfx.jbeam`, after `memeboostfx.jbeam` (slot
   `<model>_mod`). Then rerun `make_configs.py`: it only fits parts that exist.
3. Art: the `hero_<key>.py` files in `tools/superheroPack/` are placeholders (a name on yellow stripes). Fill in LOOK, design,
   theme and sound, then run `make_art.py skins|pictures|sounds`. Only Captain Hurry has a picture, also a placeholder.
4. The class in `Server/Sumo/Data/allowedConfigs.json` (`vehicles/<model>/hero_<key>_sumo.pc`, after "Meme Pack"), README, and
   `python tools/build_packs.py --plan` for the zip sizes. `deploy.ps1` keeps a server's own `allowedConfigs.json`: copy by hand.
5. Tests: a new `tests/superheroPack_test.py` that fails when a hero leaves the ranges, and heroes in the themePacks,
   memeBoost, memeBoostServer and themePacksBoost tests. No repo test has been run on this branch yet.
6. `docs/superhero-pack-balance.md` (two scripts already refer to it) with the Meme Pack proposal in numbers.
