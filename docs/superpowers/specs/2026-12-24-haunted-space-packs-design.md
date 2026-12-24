# Haunted Pack and Space Pack

Two new vehicle classes of four cars each, matching the Halloween and Space arenas. Both use the boost mod
(`Client/lua/controller/ab3.lua`) with different settings than the Christmas cars. The mod itself is not changed.

| | Haunted Pack | Space Pack |
|---|---|---|
| Cars | Burnside hearse, Marshal ghost patrol, Bastion demon, Roamer gravekeeper | SBR4 rocket, Scintilla UFO, Vivace shuttle, Sunburst rover |
| Boost | Overheat: always available, hold it as long as you dare, too long blows up the engine | Three charges from drifting and jumping: press for one, double-tap for all at once |
| Flames | Green fire | Cyan |

## Approaches

- **Settings per car on the existing mod (picked).** The mod already has overheating, stacked charges and drift
  charging. Nothing to keep in sync between players that isn't synced already.
- A second boost controller: freedom to do anything, but a copy of the mod to maintain and its own multiplayer sync.
- Changing the mod: ruled out by the request.

## Decisions

- The push per charge is weaker than on the Christmas cars (which use 8 to 10), so three at once is strong but not an instant win.
- The mod pushes forward for a positive strength only when the front wheels load first. Cars whose rear wheels load
  first need a negative strength. `tests/themePacks_test.py` checks this against the installed game.
- Cars in a class stay close in weight and power.
- Roof props are scripted models (`tools/makeCarProps.py`) with their own materials, so the classes work without the arena packs.
- The configs start from cars that already are in the mod, with parts that no longer exist in BeamNG 0.41 replaced.

## Behaviour that comes from the mod

- Space: a double-tap is worth it with full tanks. With one charge it gives a push of about 0.4 s instead of 1.2 s.
- Space: braking cancels a push and spends the charge. The next push then only lasts as long as the partly filled tank allows.
- `startingPercent` is 0.05 because the mod refuses to fire a stored charge while the tank being filled is empty.

`tests/themePacksBoost_test.lua` runs the real mod with these settings.

## Not included

Pictures of the cars (the admin menu takes those) and changes to the boost mod or to other classes.
