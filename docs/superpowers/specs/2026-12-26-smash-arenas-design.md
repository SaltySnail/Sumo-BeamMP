# Smash arenas

Four arenas inspired by the kinds of stages in platform fighters, with Final Destination as the main one.

| Arena | Driving on | Out by | Safezone | Environment |
|---|---|---|---|---|
| FinalDestination | one flat platform of 124 x 68 m in space, no rails or obstacles | the edge, all around | 30 s | night |
| Battlefield | a stage with a platform on both sides (5 m) and one above (10 m), over and under them | the edges | 45 s | sunset |
| SkyTemple | nine floating ruins from -6 to 6 m in two loops, a shrine to drive through | the edges and gaps | 60 s | day |
| StarFountain | a round fountain with six islands, every other one 3 m higher, spokes and an outer ring | the gaps | 45 s | night |

- 12 spawns or more and at least 8 goals each. Own lights, normal gravity, fits in the hall of the Sumo dojo.
- The shapes, textures and emblems are our own. No models, logos, characters, music or sounds of Nintendo.

## Approaches

1. **New scripted models (picked)**, like the other packs: `tools/smashPack`, models `sm*`, materials `sm_*`.
2. Existing Sumo blocks: quick, but Final Destination is all about its look.
3. Only FinalDestination: the other packs have four arenas, and it is easy to disable one in the admin menu.

## Decided while building (not discussed)

- "Pack" was read as four arenas, and which three join FinalDestination.
- Ramps instead of jumps in Battlefield: cars can't jump to a platform.
- The scripts only check the geometry. How it drives has to be tested in BeamNG.
