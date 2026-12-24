# Low gravity, reverse gravity and long safezone arenas

**Why:** no arena uses `safezoneTime` yet, and only three use gravity. These six should play differently from each other,
not just look different.

**Constraints**
- They must fit inside the hall of the Sumo dojo, the official map. Measured from its model, the hall is free from
  x -246 to 30, y 78 to 400 and z 410 to 528 (below z 406 it is wider). The checker enforces this box for every vertex.
- Every goal needs level ground, every spawn room for a 5.6 x 2.4 m car, and every goal a drivable or floatable route.
- Goals are picked at random (never the same one twice in a row), so nothing may depend on their order.

| Arena | Safezone | Gravity | Layout |
|---|---|---|---|
| MoonBase | 45 s | -3.5 everywhere (true moon gravity leaves too little grip) | hub crater, six plateaus, causeways and jump ramps |
| AsteroidBelt | 75 s | 0 in the gaps, normal on the rocks | 3 x 3 grid of asteroids around a station; driving off gives a push |
| MirrorCity | 60 s | reversed above the middle | two neon city blocks facing each other, joined by curved walls |
| Hourglass | 30 s | reversed above the middle | the two wooden caps of an hourglass, joined by curved walls |
| VolcanoClimb | 90 s | normal | two spiral roads from the plain up to a crater; the lava pool is out of bounds |
| PirateCove | 75 s | normal | skull island, four islands and four galleons joined by plank bridges |

**Approaches:** (1) own models from scripts, like the Christmas and Lunar New Year packs, *picked*: themed, and
repeatable. (2) existing blocks: quicker, looks generic. (3) by hand in the World Editor: can't be checked automatically.

**Gravity in the client**
- New `onSumoGravityTrigger(data, gravity, push)`, called from a trigger's `luaFunction` the way CastleIslands does.
  It works per car, so other players' cars float too. Overlapping zones are counted, the lightest wins.
- Removing the obstacles puts every car back to -9.81, also after reverse gravity. Before, a car that was still in a zone
  when the arena disappeared kept its gravity.

**Tests:** `tests/gravityZones_test.lua`; `tools/gravityPack/check_and_render.py` for fit, spawns, goals, routes and pictures.
How the jumps, flips and floats feel can only be judged by driving them.

## AsteroidBelt: help across the gaps (after the first play test)

Cars dived off the sloping edges and ended up under the next asteroid. The edges are now flat, and `SumoFloat.lua` (in the
player's own car) guides it while it is over a gap: level, 1.1 m above the islands, onto the island it was roughly aimed at,
and arriving at about 50 km/h or less. The zones also catch cars up to 6 m beside the lane and 14 m below it. There is no
help on the islands, off the outer sides of the belt, or diagonally between islands.
