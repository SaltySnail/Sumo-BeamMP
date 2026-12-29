# Arenas with moving parts

How to make one: write `tools/moving/<arena>.py` with `kit.py` and `looks.py`. `kit_demo.py` is the smallest example. The design behind it: `docs/superpowers/specs/2026-12-26-moving-arena-design.md`.

Every player's game simulates its own copy of the parts at the server's time, so a part's position may only depend on time.

## Parts: `Server/Sumo/Data/arenas/<arena>/moving.json`

`{"parts": [...]}`, at most 8 and preferably 5 or fewer that cars touch: each is a physics object with its own processor time.
What only has to look like it moves is a decor part, see below.
Every part has `type`, `position` (world, m) and, apart from arm and lift, `model`: a prop `Client/vehicles/sumo_<name>`.
The model's origin is put at `position`. Checked by `Server/Sumo/SumoMovers.lua`, moved by `Client/lua/common/sumoMoverPath.lua`.

| type | fields | motion |
|---|---|---|
| `arm` | `startAngle` (deg), `speedStart`, `speedEnd` (rad/s, > 0), `speedUpTime` (s) | turns counterclockwise. Shape is `sumo_arm`: 2-18 m, 0.3-1.3 m high, bent backwards. The only type that loses its collision when it is far behind |
| `lift` | `travel` (m), `wait`, `move`, `phase` (s) | up from `position` and back: waits, rises, waits, sinks |
| `slide` | `heading` (deg), `travel`, `wait`, `move`, `phase` | the same, horizontally in the direction `heading` |
| `turntable` | `startAngle`, `speedStart`, `speedEnd` (negative is clockwise), `speedUpTime` | turns, always solid |
| `swing` | `heading`, `angle` (deg to each side), `period`, `phase` (s) | tilts around a horizontal axis through `position` that points to `heading` |
| `roll` | `heading`, `startAngle`, `speedStart`, `speedEnd`, `speedUpTime` | a drum or propeller: turns all the way round that axis |
| `punch` | `heading`, `travel`, the beat, `phase`, `windup` (m, 0.25) | strikes in the direction `heading`: rams, gloves, and with `pitch` 90 a pad that throws cars up |
| `snap` | `heading`, `from`, `to` (deg), the beat, `phase`, `windup` (deg, 4) | the same beat, turning around the axis of a swing: jaws, flippers, falling hammers |

The beat, in s: `wait`, `warn` (winds up the other way, players see and hear it coming, at least 0.6), `out` (strikes), `hold`, `back`.
Its top speed is `(travel + windup) / 2 * pi / out`. Punches and snaps can have a `warnSound` and `hitSound`, names of files in
`Client/art/sound/movers` (made by `make_sounds.py`), and `crush`: `{"from": [x, y, z], "to": [x, y, z]}`, a box in the world. Whose car
has its middle in there at the moment the part has closed is out. With `"row": [[x, y], ...]` in it, the line through
the middle of the teeth, only cars those come down through: give it to every jaw that has fixed teeth or walls next to it.
A slide can have a `pitch` (deg up) too. `deck: true` on a part that cars drive on at the height of its origin while something stands on it.
`things: [[x, y, radius], ...]` on a turntable: what stands on it, so a car that lies on top is reset beside it.
A swing or snap of a positive angle moves +y of the model up.

When they move is set per arena in the arena editor (admin menu, the weather section): `"motion"` in its entry of arenas.json.
`always` (the default, left out): from the moment they spawn, also in the editor, the vote picture, between rounds and during the
countdown, on a clock time every client shares (`SumoMovers.IDLE_START`); at GO they start the round's motion and catch up.
`round`: they stand at their start until GO. `off`: they never move. A player who joins while they move gets them where they are.

### Decor parts: moving things that no car can reach

`"decor": true` and `"shape": "/art/MovingPackAssets/<Arena>_<Name>.dae"` instead of `model`: the same types and motion fields,
but the clients spawn a TSStatic without collision and move it themselves every frame from the shared clock, with
`sumoMoverPath.pose`. No vehicle, no physics, no jbeam, nothing sent over the network. Up to 24 per arena, beside the 8 that
cars touch. For everything out of reach: a Ferris wheel and its gondolas, a canopy, background cogs, pulleys, a record, needles.
Cars drive straight through it, so `check.py` makes sure it never comes within 3 m of a goal or spawn.
- `offset: [x, y, z]`: where on the part the shape's origin hangs, seen from the part. `upright: true`: the shape keeps its
  `heading` and doesn't tilt, so a gondola stays level while its wheel turns (one part per gondola, with the wheel's motion).
- A turntable turns around the vertical axis, a roll or swing around the horizontal one that points to `heading`: a decor part on a
  slanted axis can't be made.
- `spin` (turntables only): the shape also turns around its own x axis, that many times as fast. A ball of radius r at offset
  `[q, 0, 0]` with spin `-q / r` rolls over the floor. What cars bump into is a turntable part inside it, see `idol_thief.py`.
- `crush` and `reach` are ignored, sounds still play. Made with `k.decor(name, visual, far=...)` and `kit.decor(name, type=..., ...)`.
- What it saves: every physics part is a vehicle on every client, with its own physics at 2000 steps a second. A decor part is one
  transform a frame. The Carousel canopy was such a vehicle (128 nodes, 480 beams): now 6 physics parts and 16 decor parts there.

`reach` (m, 18 if left out) says how far a part gets from its position, without the `travel` of a slide. The referee leaves
wrecks within it alone, so don't make it larger than needed. A swing also has to reach the cars below it.
`heading`: 0 is +x, counterclockwise. The model's +x points there. A swing turns around the model's x axis, so a hammer hangs
down from the origin (negative z) and swings along the model's y; a seesaw lies around the origin.
A lift or slide takes `2 * (wait + move)` s per cycle, its top speed is `travel / 2 * pi / move`.

`joint` (m): only for the checks, the game ignores it. A part that cars drive onto lies `kit.SEAM` (4 cm) from the fixed floor and says
`joint=kit.JOINT`, otherwise check.py wants 15 cm there and joins.py finds that a wheel feels it. For a floor that tilts at such a
seam there is `kit.hinged_floor`. Low gravity: `kit.gravity`. Moving water, code or clouds: `scroll` of `Kit.material`.

## Making it

`kit.py`: `Kit(arena)` has `texture`, `normal`, `material`, `static` (a fixed model), `prop` (a moving part), `arena`, `save`, and there are
`world()` and `floor_cells()` for collision to drive on. `Mesh` is in `tools/halloweenPack/meshes.py`: `box`, `lathe`, `loft`, `ball`, `tube`,
`prism`, `add`. `looks.py` has the detail: chamfered boxes, cushions, plates with a trim, rings, fences, bulbs, ropes, cogs, letters,
striped poles, and textures. Everything made is overwritten, so change the script, never the files.

```
blender -b --factory-startup --python tools/moving/<arena>.py                          make it
blender -b --factory-startup --python tools/moving/smooth.py -- <arena>                hidden walls at the joints go, the generator does this too
blender -b --factory-startup --python tools/moving/check.py -- <arena>                 collisions, room, and whether every goal can be reached
blender -b --factory-startup --python tools/moving/joins.py -- <arena> --approve       steps and gaps where pieces join, and drums
blender -b --factory-startup --python tools/moving/render.py -- <arena>:250:5 --out <folder> --size 1280x720    look at it
blender -b --factory-startup --python tools/moving/render.py -- <arena>:250:5          the picture players vote with
nvim -l tests/movingArenas_test.lua                                                   the files
python tests/movingJoins_test.py                                                      drums, and whether joins.py passed on these files
```

`joins.py` has to pass before a commit: `--approve` writes what passes to `joins_passed.json`, and the test fails for an arena that changed
since. A joint that is meant to be like that goes in `joins_allowed.json` with the reason. How to join pieces smoothly is in the skill
`arena-smooth-joins` (`~/.claude/skills/arena-smooth-joins/SKILL.md`), in short:

- No step above 1 cm and no gap above 6 cm where cars drive from one piece onto another, over the full width. A piece that overlaps
  another lies 0.8 cm higher (0.5 to 1 cm): less flickers, more is felt.
- Two solid pieces against or on each other have a wall between them, hidden under the road. A tyre sinks a little into the floor, hits
  that wall and bursts, also when both pieces are perfectly level. `smooth.py` takes the upper 12 cm of those walls away and makes a
  slope where one piece ends on another. `kit.save` calls it, `joins.py` fails without it. In the game, 4 cars at 40 and 55 m/s, 24 drives
  each, done twice: 16 and 14 burst a tyre on boxes with a lip of 5 mm, 12 and 0 on two level boxes, none after `smooth.py`, none on one floor.
- What cars drive onto when it rests (lift, slide, swing) stops 3 to 5.5 cm from the floor. Its end is no deeper than it can swing in there.
- A drum that cars drive along lies `kit.drum_rise(radius)` above the floor, with `kit.cradle(...)` on the floor at both ends, collision
  from `kit.drum(...)` and `rolls=True` on `prop`. It may have 200 nodes (`MAX_ROLL`), at 0.4 rad/s or slower.

- Collision apart from the looks: few, large, simple closed shapes for fixed things. A prop has at most 170 nodes, not more than 2.5 m
  apart where cars touch it. What cars can reach and see must be solid, and what is solid must be seen.
- Closed shapes, turned outwards (Mesh does that). No two faces in the same plane: they flicker. Leave 2 cm or let things sink in, 0.8 cm where cars drive.
- The nodes of a prop's surfaces that tyres stand on (up to 60 degrees steep) don't collide, the triangles do: a tyre sinks into them a
  little and a node that collides catches it and pops it. `build_parts.write` does that, `tests/moverCollision_test.lua` checks it and
  that every prop faces outwards.
- Names of models never end in a digit. Names of props start with `sumo_`.
- Budget: 150,000 triangles for all fixed things and 20,000 per prop, 6 MB of files, at most 8 textures of 512 x 512.
- Detail that is small on screen gets a simpler copy: `k.static(name, visual, collision, far=simple)` writes `name_L120` and `name_L12`,
  like the game's own models, and the game shows the simple one when the model is smaller than 120 pixels. check.py and render.py only
  count the detailed one.
- Every surface a texture or a clear material of its own, trims along edges so drivers see where the floor ends.

## Rules for a fair arena

- Middle at (-106.7, 230.6, 435), use `k.arena()`: its coordinates start there. Stay inside x -139..136, y -152..169, z -35..91 of it (the
  dojo hall), and with everything that is driven on inside -58..58 (check.py looks no further).
- 0.3 m between a moving part and anything else, so it never touches, except where cars drive onto it: see the joints above. Cars are about 2 x 4.5 m, 1.5 m high.
- Except where cars drive onto a floor that turns: wheels get stuck in such a gap and catch on every lip. There the solid rim goes on 15 cm
  under the edge of the platforms (parts don't collide with fixed things) and comes up 1.5 cm where they end, with 6 cm between what one
  sees: `flush` in turntables.py, `ring_floor` in carousel.py. What leads onto it ends level, a ramp gets a flat piece first. check.py
  drives over the edge in every direction. Use `asphalt_wet` and friction 0.6 on what turns, more grip snags tyres.
- A part never crushes a car against something solid, unless it is a jaw with `crush` that warns clearly: a pusher pushes towards an open
  edge, a lift or tilting platform is so deep that no car gets under it, a hammer passes 0.4 m above the floor with nothing beside it.
- Platforms that carry cars: at most 2.5 m/s2, so a parked car stays on them, and lifts at most 1.6 m/s. Things that sweep over a
  whole floor: 5 m/s at first, at most about 12 m/s. Things with a fixed place and rhythm, like rams, gloves and hammers: 7-12 m/s.
  Pads that throw cars: 6-10 m/s, and never the only way to a goal.
- 8 goals or more on fixed floor, not on a part. 12 spawns or more on fixed floor, out of reach of every part, 5 m apart.
- Every goal can be reached from every spawn within 80% of `safezoneTime`, waiting for the parts included. Set it to fit (30-60 s).
- 10-18 lights. The hall is dark.
