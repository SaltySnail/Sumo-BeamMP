# Meme Pack

A vehicle class of four cars with meme skins and over-the-top boosts. Light cars reach the zone first but get shoved
out easily, heavy cars are slow but hard to move.

| Config | Car | Weight | Boost | What it does |
|---|---|---|---|---|
| `vehicles/autobello/meme_sneezy_sumo.pc` | Sneezy Bello | lightest | Turbo Sneeze | ACHOO: an instant forward kick, 3 charges |
| `vehicles/pigeon/meme_boing_sumo.pc` | Boing Pigeon | light | Giant Boing | jumps straight up, over a push, 2 charges |
| `vehicles/fullsize/meme_honk_sumo.pc` | Honk Lord | medium | Horn of Doom | a horn blast shoves every car close by away |
| `vehicles/van/meme_chonk_sumo.pc` | Absolute Chonk | heaviest | Belly Flop | hops, slams down, the landing shoves cars away |

Class name in `allowedConfigs.json`: `"Meme Pack"`.

## How a meme boost works

- The boost mod (`Client/lua/controller/ab3.lua`) still does the charging, the tanks, the key, the flames and the
  gauge stages. Its own push is off (`physBoostStrength` and `engBoostStrength*` 0).
- A second controller, `Client/lua/controller/sumoMemeBoost.lua`, sees the moment ab3 starts boosting (its `abActive`
  local, read the same way as `SumoBoostState.lua` does) and tells the game engine Lua.
- `Client/lua/ge/extensions/SumoMemeBoost.lua` (loaded from `modScript.lua`) does the effect on the player's own car
  with `applyClusterVelocityScaleAdd` (one velocity change of the whole car: no forces, nothing breaks), and sends it
  to the server. The server (`Server/Sumo/SumoMemeBoost.lua`) passes it to every client. Each client shows the label,
  plays the sound on that car and, for a shockwave, shoves its own cars that are within reach. So every car is moved
  by its owner, like any car in BeamMP.

## The controller entry in a car's boost jbeam

Next to the `ab3` entry in `Client/vehicles/<model>/memeboostfx.jbeam`:

```
["sumoMemeBoost", {"kind":"honk", "shove":9, "radius":9}],
```

| Field | Kinds | Meaning |
|---|---|---|
| `kind` | all | `sneeze`, `boing`, `honk` or `slam` |
| `push` | sneeze | m/s added forward (backward in reverse) |
| `hop` | boing, slam | m/s added upward |
| `slam` | slam | m/s added downward once the car starts falling |
| `shove` | honk, slam | m/s a car right next to it gets, less further away, zero at `radius` |
| `radius` | honk, slam | m |

Hard limits in the game engine Lua: push 14, hop 12, slam 16, shove 12, radius 14. One meme boost per car per
0.75 s, whatever the settings say. A shoved car gets `shove * (1 - distance / radius) * massFactor`, with
`massFactor = clamp(1500 / its mass, 0.45, 1.6)`: a heavy car is harder to move. Plus 1.5 m/s up so it doesn't dig in.

## Skins

Each car has a `paint_design` part `<model>_skin_sumomeme` (global skin `sumomeme`) with its own art on the model's UV
layout, made by `tools/memePack/make_skins.py`. Original drawings and text only, no logos or faces of real people.

## Referee

The meme boosts are short velocity changes, so the "endless boost" streak stays short. Meme Pack gets its own
fixed limits (`SumoReferee.CLASS_LIMITS`), above what a sneeze on top of top speed reaches. Shoved cars of other
classes only get a few m/s, well below the limits. The server refuses shockwaves from players that are not in the
Meme Pack during a round.
