# Arenas with moving parts

How to make one. `tools/carousel/` is the example: `build_parts.py` makes the props, `build_arena.py` lays out the arena,
`tests/carousel_test.lua` checks it. The design behind it: `docs/superpowers/specs/2026-12-26-moving-arena-design.md`.

Every player's game simulates its own copy of the parts at the server's time, so a part's position may only depend on time.

## Parts: `Server/Sumo/Data/arenas/<arena>/moving.json`

`{"parts": [...]}`, at most 8 and preferably 5 or fewer: each is a physics object with its own processor time.
Every part has `type`, `position` (world, m) and, apart from arm and lift, `model`: a prop `Client/vehicles/sumo_<name>`.
The model's origin is put at `position`. Checked by `Server/Sumo/SumoMovers.lua`, moved by `Client/lua/common/sumoMoverPath.lua`.

| type | fields | motion |
|---|---|---|
| `arm` | `startAngle` (deg), `speedStart`, `speedEnd` (rad/s, > 0), `speedUpTime` (s) | turns counterclockwise. Shape is `sumo_arm`: 2-18 m, 0.3-1.3 m high, bent backwards. The only type that loses its collision when it is far behind |
| `lift` | `travel` (m), `wait`, `move`, `phase` (s) | up from `position` and back: waits, rises, waits, sinks |
| `slide` | `heading` (deg), `travel`, `wait`, `move`, `phase` | the same, horizontally in the direction `heading` |
| `turntable` | `startAngle`, `speedStart`, `speedEnd` (negative is clockwise), `speedUpTime` | turns, always solid |
| `swing` | `heading`, `angle` (deg to each side), `period`, `phase` (s) | tilts around a horizontal axis through `position` that points to `heading` |

`reach` (m, 18 if left out) says how far a part gets from its position, without the `travel` of a slide. The referee leaves
wrecks within it alone, so don't make it larger than needed. A swing also has to reach the cars below it.
`heading`: 0 is +x, counterclockwise. The model's +x points there. A swing turns around the model's x axis, so a hammer hangs
down from the origin (negative z) and swings along the model's y; a seesaw lies around the origin.
A lift or slide takes `2 * (wait + move)` s per cycle, its top speed is `travel / 2 * pi / move`.

## Props

`write()` and `block()` in `tools/carousel/build_parts.py`; add your colours to its `COLORS`, with names starting with `sumo_`.
At most about 60 nodes, not more than 2.5 m apart where cars touch it. Always closed shapes, triangles counterclockwise from outside.
Generate them, never edit the files by hand.

## Rules for a fair arena

- Middle at (-106.7, 230.6, 435), use the `Arena` class. Stay inside x -246..30, y 78..400, z 400..526 (the dojo hall).
- 0.3 m between a moving part and anything else, so it never touches. Cars are about 2 x 4.5 m, 1.5 m high.
- A part never crushes a car against something solid: a pusher pushes towards an open edge, a lift or tilting platform is so deep
  that no car gets under it, a hammer passes 0.4 m above the floor with nothing beside it.
- Platforms that carry cars: at most 2.5 m/s2, so a parked car stays on them, and lifts at most 1.6 m/s. Things that sweep over a
  whole floor: 5 m/s at first, at most about 12 m/s. Things with a fixed place and rhythm, like rams and hammers: 7-9 m/s.
- 8 goals or more on fixed floor, not on a part. 12 spawns or more on fixed floor, out of reach of every part, 5 m apart.
- Every goal can be reached from every spawn within `safezoneTime`, waiting for the parts included. Set it to fit (30-60 s).
- 10-18 lights. The hall is dark. Existing models are fine: `/art/ind_platform_10x10` (top 0.0738 m above its origin, legs of 22 m),
  `ind_platform_10x5`, `buildingblock_concrete` (4 x 1 x 2 m, may be scaled per axis), ramps, containers.
