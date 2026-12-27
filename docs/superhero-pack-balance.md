# Superhero Pack balance

Five made-up heroes on cars of the same weight and power. Unlike the Meme Pack, no car is better at pushing than the others:
what sets them apart is their power. Each car's power is about as strong as the others'.

| | Inspector Midnight | Captain Hurry | Professor Rivet | Gale Warning | Boulder Dad |
|---|---|---|---|---|---|
| Car | Vivace Ardente | ETK K-Series coupe | ETK 800 sedan | Vivace hatch | ETK 800 wagon |
| Weight | 1518 kg | 1547 kg | 1572 kg | 1574 kg | 1587 kg |
| Length x width | 4.28 x 1.88 m | 4.45 x 1.93 m | 4.67 x 1.87 m | 4.35 x 1.87 m | 4.67 x 1.87 m |
| Centre of gravity | 0.51 m | 0.48 m | 0.52 m | 0.56 m | 0.53 m |
| Weight on the front | 58% | 50% | 50% | 55% | 49% |
| Power | 312 hp | 305 hp | 305 hp | 312 hp | 305 hp |
| Power per tonne | 205 hp | 197 hp | 194 hp | 198 hp | 192 hp |
| Driven wheels | AWD, locked | AWD, locked | AWD, locked | AWD, locked | AWD, locked |
| Grip limit | 13.5 kN | 13.8 kN | 13.9 kN | 13.8 kN | 13.9 kN |
| Push at 5 / 20 m/s | 13.5 / 10.8 kN | 13.8 / 9.0 kN | 13.9 / 9.0 kN | 13.8 / 10.8 kN | 13.9 / 9.0 kN |
| Power | Grapple Line | Hurry Up | Coil Blast | Updraft | Ground Pound |

All five have the same tyres (245/40 R18 sport on 18x9 wheels), semi-race brake pads, a roll cage, race radiator and
engine mounts, limited slip differentials, a six-speed manual and no driving aids. These numbers are calculated from the
game's part files with `python tools/car_balance.py`, not measured in the game.

## The ranges

`tests/superheroPack_test.py` fails when a hero leaves these:

| | Allowed | Now |
|---|---|---|
| Weight, heaviest against lightest | within 5% of the average | 4.4% (1518 to 1587 kg) |
| Power per tonne | within 8% | 6.6% (192 to 205 hp) |
| Grip limit | within 5% | 3.0% (13.5 to 13.9 kN) |
| Centre of gravity | within 0.1 m, at most 0.6 m | 0.48 to 0.56 m |
| Tyres | the same on all five | yes |
| Driven wheels | all four, transfer case locked | yes |
| Power strength (below) | 1.6 m, +-15% (1.36 to 1.84 m) | 1.49 to 1.76 m |

The power per tonne spread is wider than the weight spread because the two Vivaces have a slightly stronger engine and
the Ardente is the lightest.

## The powers

Every power has one charge. It refills itself in 8 s, standing still or driving, once the power and its lockout are over
(1.15 s), so one comes about every 9 s. The first one comes 5 s after the start (3 of the 8 s are already charged). In
reverse a power that aims (Coil Blast, Grapple Line) goes out the back, and Hurry Up dashes backwards.

| Power | What it does | Numbers | Strength |
|---|---|---|---|
| Hurry Up | dashes forward | 7.5 m/s | 1.76 m |
| Ground Pound | hops, slams down, the landing shoves every car close by | hop 4, slam 5, shove 6.2 m/s, reach 9 m | 1.55 m |
| Coil Blast | shoves the cars in front of the nose | shove 6 m/s, reach 10 m, 40 degrees to each side | 1.69 m |
| Grapple Line | pulls the cars in front of the nose towards the hero | pull 4.6 m/s, reach 14 m, 40 degrees to each side | 1.56 m |
| Updraft | throws every car close by up and away | shove 3.6 m/s, lift 3.5 m/s, reach 9 m | 1.49 m |

**Strength** is how far the power moves a 1500 kg car standing 4.5 m away (in front for the powers that aim): the shove
gets weaker towards the edge of its reach, the car flies for as long as its lift keeps it up (every shoved car gets at
least 1.5 m/s up), then slides to a stop at 8 m/s². As a formula, with v the speed it gets and lift the speed up:
`v * 2 * lift / 9.81 + v^2 / 16`. Hurry Up moves the hero, not the other car: it counts as half its speed, braked at
4 m/s², because the hit passes on about half and the car keeps driving.

As with the Meme Pack, a shove is multiplied by 1500 kg / weight (between 0.45 and 1.6), so all five heroes get 0.95 to
0.99: the same.

## Who beats whom

- **Captain Hurry** is the only one whose power works at any distance, as long as the aim is right. It does nothing to a
  car that steps aside, and a dash at the edge can throw Hurry out instead.
- **Boulder Dad** hits all round, so is strongest in a crowd in the middle. The hop takes most of a second, enough for a
  car to drive out of the 9 m reach or for Captain Hurry to dash into the wagon in the air.
- **Professor Rivet** hits hardest, but only in front. A car beside or behind the sedan is safe.
- **Inspector Midnight** reaches furthest (14 m) and pulls instead of pushing: a car near the edge comes back in, and a car
  in front flies past if Midnight steps aside. With Midnight at the edge, a pull drags the other car in and both may go.
- **Gale Warning** shoves the least, but the lift takes the grip off a car for over half a second, so a push right after
  it does more. Against a car already sliding at the edge it is often enough.

## Compared with the Meme Pack

| | Superhero Pack | Meme Pack |
|---|---|---|
| Weight | 1518 to 1587 kg | 720 to 2664 kg |
| Length | 4.28 to 4.67 m | 3.27 to 5.65 m |
| Centre of gravity | 0.48 to 0.56 m | 0.44 to 0.85 m |
| Power per tonne | 192 to 205 hp | 97 to 180 hp |
| Grip limit | 13.5 to 13.9 kN | 4.2 to 9.6 kN |
| Driven wheels | all four | rear |
| Power strength | 1.49 to 1.76 m | 0 to 2.03 m |
| Referee limits | top speed 75 m/s, 12 s of hard acceleration | the same |

The same measure for the Meme Pack's boosts, against a 1500 kg car 4.5 m away:

| | Sneezy Bello | Boing Pigeon | Honk Lord | Absolute Chonk |
|---|---|---|---|---|
| Boost | Turbo Sneeze, push 8 | Giant Boing, hop 8 | Horn of Doom, shove 7.5, reach 9 | Belly Flop, shove 8.5, reach 8 |
| Strength | 2.00 m, three charges | 0 (dodges) | 2.03 m | 2.00 m |
| Weight factor when shoved | 1.6 | 1.6 | 0.86 | 0.56 |

The Meme Pack is meant to be overpowered and uneven: that is the joke. Its boosts are about 25% stronger than a hero's,
and how hard a car is thrown depends on its weight about three times over.

## Evening out the Meme Pack (done 2026-12-27)

Keep it silly, but stop one boost from being twice the next. Bring every boost that pushes to 2.0 m, a quarter above the
heroes, and keep the weights and the dodge:

| | Before | Now | Strength |
|---|---|---|---|
| Turbo Sneeze | push 9, three charges | push 8, three charges | 2.53 m to 2.00 m |
| Horn of Doom | shove 7.5, reach 9 | unchanged | 2.03 m |
| Belly Flop | shove 10, reach 8 | shove 8.5, reach 8 | 2.53 m to 2.00 m |
| Giant Boing | hop 8 | unchanged | dodges |

Belly Flop still hits a light car at 1.6 times that, Absolute Chonk still hardly moves. `tests/memePack_test.py` checks
that every pushing boost stays at 2.0 m +-10%. If the light cars still fly out too easily in the game, the next step would be to raise `MASS_FACTOR_MAX` in `SumoMemeBoost.lua` from 1.6 to 1.3
(about 20% less for both light cars). That applies to the Superhero Pack too, which doesn't notice it at 0.95 to 0.99.
The boosts are one number each in `Client/vehicles/<model>/memeboostfx.jbeam`; `tests/memePack_test.py` keeps checking
the limits.

## How close the calculation gets

`python tools/car_balance.py --check etk800 etkc vivace` calculates the game's own configs of these three cars and
compares them with the weight and power the game lists for them. Of 71 configs:

- **Weight** is within 3.7% for all of them, half within 1.7%.
- **Power** is within 1.8% for 90% of them, half within 1.3%. Not calculated: electric cars (4, shown as 0 hp), and one
  tuned ETK coupe comes out 24% low.
- **Driven wheels** agree for all but the electric ones.

30 newer Vivace configs are written in a format the script doesn't read yet (no `mainPartName`) and were skipped. The
hero configs themselves are in the old format.

## Not calculated, to try in the game

- How much damage a car takes before it stops driving (the ETKs have a roll cage, the Vivaces too, at the rear seats).
- Turning circle, and how much of the calculated grip the tyres really give.
- How much of a hit passes on to the other car: the Hurry Up strength assumes half.
- Whether the boost flame on the two ETKs sits on the exhaust tip: its position is set in
  `Client/vehicles/{etkc,etk800}/heroboostfx.jbeam` without having seen it.

## Changing it

The powers are in `Client/vehicles/<model>/heroboostfx.jbeam` (the Vivace and ETK 800 files hold two heroes each), the
cars in `tools/superheroPack/make_configs.py`, which writes the `.pc` files and prints the table above, and the art in
`tools/superheroPack/hero_<key>.py` (`make_art.py skins|pictures|sounds`). Tests: `tests/superheroPack_test.py`,
`tests/themePacks_test.py`, `tests/themePacksBoost_test.lua`, `tests/memeBoost_test.lua` and
`tests/memeBoostServer_test.lua`.
