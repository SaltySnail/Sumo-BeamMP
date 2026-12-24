# Space arenas

**Why:** the space maps (MoonBase, AsteroidBelt) are liked. Four more, where the spaceships are what you drive on.

| Arena | Safezone | Gravity | Layout |
|---|---|---|---|
| StarCarrier | 45 s | normal | 226 m flight deck, raised stern with the bridge tower, two hangar pods, parked fighters |
| ShuttleLaunch | 60 s | normal | launch pad with a shuttle on its tower, four service platforms at 3 and 6 m, four landing pads between them |
| RingStation | 60 s | -3.5 everywhere | hub and ring, two bridges and two pairs of jumps between them, four docked haulers |
| Shipyard | 75 s | 0 in four gaps, normal elsewhere | half-built hull, four hull sections, gantry bridges; floating like in AsteroidBelt |

**Constraints:** everything fits in the hall of the Sumo dojo. Goals and spawns are level and clear, edges do not catch cars.
The gaps of the Shipyard are 45 m between edges of 30 m or more, the sizes `SumoFloat.lua` is tested with.

**Lights:** point lights follow the night rule of all arenas. Engine glow and runway lights have `nightLight` "0" and always
burn. Glowing materials always glow.

**Approaches:** (1) an own pack with scripted models, *picked*, like the other packs; shared mesh and layout helpers are
imported from `tools/gravityPack`. (2) more models in the gravity pack: mixes themes. (3) existing blocks: looks generic.

## Tasks
1. `tests/spaceArenas_test.lua`: safezone times, models exist, goals and spawns in bounds, fallen cars out, always-on lights.
2. `tools/spacePack/make_materials.py`: textures and materials `sp_*` for every level.
3. `tools/spacePack/build_models.py`: models `Client/art/SpacePackAssets/sp*.dae`.
4. `tools/spacePack/build_arenas.py`: obstacles, goals and spawns.
5. `tools/spacePack/check_and_render.py`: fit, places, light, routes, edges, jumps, gaps and pictures. Also `tools/check_flicker.py`.

How it feels to drive can only be judged in BeamNG.
