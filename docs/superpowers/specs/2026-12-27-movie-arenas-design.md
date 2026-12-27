# Movie arenas: design

Six arenas that make you think of a famous film scene at one glance, each with another way of playing. Asked by Julian on 27 December 2026:
"arenas that reference famous movie scenes, with animated stuff and moving parts and low gravity if applicable".

Everything is made here: no files, music, logos, names of films or faces of actors. The scene is evoked, not copied.
Built with `tools/moving/kit.py`, checked with `check.py`, `joins.py`, `tools/check_flicker.py` and `tests/movieArenas_test.lua`.

| key | name | scene | how it plays | gravity | looks |
|---|---|---|---|---|---|
| `IcebergAhead` | Iceberg Ahead | an ocean liner breaks in two beside an iceberg | bow and stern tilt in turn, everybody slides | normal | starry night, warm portholes, blue ice |
| `IdolThief` | Idol Thief | a boulder rolls after whoever took the golden idol | keep ahead of the boulder on its ring track, or duck into an alcove | normal | jungle temple, torches |
| `BigApe` | Big Ape | a giant ape on a skyscraper, biplanes around it | king of the hill on terraces that his fists pound | normal | city lights at dusk |
| `CodeRain` | Red or Blue | rooftops inside a computer dream | low gravity jumps from roof to roof, launch pads, a train that sweeps the middle | -4 | black and green, falling code |
| `BalloonHouse` | Balloon House | a house that flies away on thousands of balloons | floating gardens that rise, drift and rock, long soft jumps | -5.5 | bright day, all colors |
| `DinoGate` | Dino Gate | the great gates of a dinosaur park | time the gates, mind the tyrant's jaws, ride the long-neck | normal | jungle night, torches, floodlights |

Left out: the space fortress, a spinning space station and a dream city (Star Carrier, Ring Station and Mirror City are close to those),
the shark (Kraken Bay), the clock tower (Pocket Watch).

New in the shared code, all optional: `spin` for decor on a turntable (the boulder), `kit.hinged_floor` with `joint` (a floor that tilts at its
edge and joins without a gap), `kit.gravity`, scrolling materials and ten sounds. The arenas have their own zip, `SumoAssets_Movies.zip`.
