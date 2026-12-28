# Easter arenas

Four Easter themed arenas, made the same way as the Halloween pack, so there is a set ready for the Easter season.

## The arenas

| Arena | Driving on | Out by | Safezone time |
|---|---|---|---|
| EggBasket | the woven floor of a basket, painted eggs as solid obstacles | the gaps in the rim | 30 s |
| CrackedEgg | two halves of a broken egg, joined by the yolk and narrow bridges | the cracks, the edges | 45 s |
| BunnyBurrow | a grassy hill with a giant bunny on top and a carrot patch | open rabbit holes, the edge | 45 s |
| ChocolateFactory | chocolate bars and egg moulds with wafer bridges | the chocolate river | 60 s |

- 12 spawns and at least 8 goals each. Own lights, pastel colors, normal gravity.
- Everything fits in the hall of the Sumo dojo, like the other packs.

## Approaches

1. **New scripted models (picked)**: the look can be made to fit and the files stay small.
2. The egg and basket of the Transporter mod: the basket alone is 30 MB, and they are props, not something to drive on.
3. Only models Sumo already has: quick, but it doesn't look like Easter.

## Decided while building (not discussed)

- Models are in `Client/art/EasterPackAssets` with the prefix `ea`, textures in `SumoMaterials` with `ea_`.
- `tools/easterPack` imports the mesh and layout helpers of `tools/halloweenPack` instead of copying them.
- How it drives has to be tested in BeamNG, the scripts only check the geometry.
