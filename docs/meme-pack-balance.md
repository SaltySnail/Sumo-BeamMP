# Meme Pack balance

The light cars reach the zone first and get shoved out easily, the heavy cars are slow and hard to move.

| | Sneezy Bello | Boing Pigeon | Honk Lord | Absolute Chonk |
|---|---|---|---|---|
| Weight | 715 kg | 800 kg | 1820 kg | 2700 kg |
| Power | 125 hp | 130 hp | 225 hp | 265 hp |
| Power per tonne | 175 hp | 160 hp | 125 hp | 100 hp |
| Top speed | 200 km/h | 200 km/h | 230 km/h | 200 km/h |
| Getting away | quickest | quick | average | slow |
| Tyres | sport, wide at the back | race, narrow | rally | heavy duty |
| Brakes (strongest possible) | 18 m/s² | 13 m/s² | 13 m/s² | 11 m/s² |
| Boost | Turbo Sneeze: 8 m/s forward | Giant Boing: 8 m/s up, a 3.3 m jump of 1.6 s | Horn of Doom: shove 7.5 m/s, reach 9 m | Belly Flop: hop 5, slam 7, shove 8.5 m/s, reach 8 m |
| Charges | 3, starts with 1 | 2, starts with 1 | 1, first after 5 s | 1, first after 6 s |
| Refill | 6 s of driving or 3 s of drifting | 7 s of driving, 5 s of drifting or 4 s in the air | 7 s, also standing still | 9 s, also standing still |
| Horn from 4 m away | 6.7 m/s | 6.7 m/s | can't hit itself | 2.3 m/s |
| Belly Flop from 4 m away | 6.8 m/s | 6.8 m/s | 3.5 m/s | can't hit itself |

These numbers are calculated from the game's part files, not measured in the game. For the unmodified versions of these
cars the same calculation is within 9% of the weight and 14% of the power the game lists, and the table is corrected for
that. Top speeds are rough, an arena is too small to reach them. Brakes are limited by grip before they get that strong.

## Why these numbers

- **Weight decides who gets shoved.** A shove is multiplied by 1500 kg / weight, between 0.45 and 1.6. Both light cars are
  at the 1.6 limit, Honk Lord gets 0.8 and Absolute Chonk 0.55.
- **Boing Pigeon carries a 230 kg crate** strapped to its bed. Without it the car is the lightest of the pack. It uses the
  four-wheel body, which should land more safely than the three-wheeler (not tried in the game).
- **The light cars have to drive for their charges**, so waiting in the middle gives them nothing. The heavy cars refill on
  their own, but only ever hold one charge, and don't have it at the start of a round.
- **Belly Flop slams at 7 m/s**, not the 12 of the first plan. The van then lands at 8.6 m/s, like a drop of 3.8 m. With 12
  it would be 8.6 m and the van would wreck itself. The shove doesn't depend on how hard it lands.
- **Horn of Doom is a bit weaker than first planned** (7.5 instead of 8 m/s), because it works instantly and on all sides.
- **Every boost that pushes moves a car about as far** (2.0 m for a 1500 kg car 4.5 m away, the measure of
  docs/superhero-pack-balance.md), a quarter more than a Superhero Pack power. Turbo Sneeze went from 9 to 8 m/s and
  Belly Flop's shove from 10 to 8.5 m/s for that; before, both moved a car 2.5 m against the horn's 2.0 m.

## Who beats whom

- **Sneezy Bello** is first in the zone and can hit three times in a row, but one horn or flop from close by throws it out.
  Against Absolute Chonk a full sneeze moves the van about 2 m/s at most. Best against Boing Pigeon and an empty Honk Lord.
- **Boing Pigeon** jumps over a push, so a sneeze goes under it and off the edge. A shockwave still reaches it in the air,
  only weaker. It has nothing to push a heavy car with.
- **Honk Lord** clears light cars out of the zone every 7 seconds and is an easy target in between. The horn hardly moves
  Absolute Chonk.
- **Absolute Chonk** wins every shoving match and is last in the zone. The flop takes over half a second to land, enough to
  drive or jump out of its 8 m reach.

## Compared with the other classes

Weight and power here are the raw calculated values, before the correction above.

| Class | Weight | Power per tonne |
|---|---|---|
| Bangers Super Light | 380 to 580 kg | 107 to 159 hp |
| Mini Class | 830 to 1310 kg | 116 to 207 hp |
| Bangers Light | 720 to 1610 kg | 121 to 247 hp |
| Space Pack | 1450 to 1660 kg | 122 to 162 hp |
| Bangers Heavy | 1420 to 2380 kg | 117 to 202 hp |
| **Meme Pack** | 680 to 2660 kg | 105 to 194 hp |

The engines are ordinary for Sumo. What stands out is the spread in weight, the widest of these classes, and the boosts.

## Lights

Headlights, tail lights, brake lights, indicators front and rear and reverse lights are fitted on all four cars. The
Autobello has no reverse lights in the game, so its boost part adds two white bulbs at the rear bumper.

## Changing it

The boosts are in `Client/vehicles/<model>/memeboostfx.jbeam`, weight and engine in the `.pc` files. Tests:
`tests/memePack_test.py`, `tests/themePacks_test.py`, `tests/themePacksBoost_test.lua` and `tests/memeBoost_test.lua`.
