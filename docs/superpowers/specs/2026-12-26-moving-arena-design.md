# Moving arena: design

> Extended on 27 December 2026: 8 arenas instead of one, with three more kinds of parts. The arenas hang around (-106.7, 230.6, 435), the arm ends at 0.7 rad/s and 8 of the 12 spawns of Carousel are on the ring. `tools/moving/README.md` is up to date.

Status: waiting for approval. Items marked **(my call)** were not discussed; change them freely.

## What and why

Julian asked for "an arena or multiple arenas that have moving parts", and wants the parts to both **knock cars off** and
**carry them**. I think the point is a round where the arena itself is a threat and an opportunity, instead of only the
other cars. This design covers one arena plus the reusable parts for more of them.

**Goals**
- One playable arena, `Carousel` **(my call)**, with a sweeping arm and two lifts.
- Every player sees the parts in nearly the same place, also with a high ping.
- Another arena with moving parts needs only data files, no new code.
- Existing arenas behave exactly as before.

**Not in this version**
- Placing or editing moving parts in the World Editor or the admin menu. Their file is edited by hand.
- Teaching the test bots to use lifts. On this arena they stay on the level they are on.
- Other kinds of parts (tilting or vanishing floors, sideways platforms).

**It fails if** hits feel unfair because a player was hit by something they did not see, if cars get stuck in a lift, or if
parts stay behind after a round.

## Approaches considered

1. **Every client simulates its own copy, driven by a shared clock.** No lag from syncing. Needs a small hook so BeamMP does
   not register the parts as player cars. *Chosen by Julian after the comparison, and proven in the test.*
2. One client owns the parts and BeamMP syncs them. Lags for everyone else, and the parts vanish when the owner leaves.
3. Static objects that jump between positions. Cannot push or carry smoothly.

Test results and code: `spikes/moving-arena/README.md`. The spike is throwaway; its method is reused, not its files.

## The arena

Top view, each cell is one existing `ind_platform_10x10` (10 x 10 m), `x` to the right and `y` up, centre at (0, 0):

```
   R R R R R R R R      R  ring, floor 4 m above the middle
   R . . . D . . R      M  middle, floor at 0
   R . M M M M . R      L  lift, 10 x 10 m, moves between 0 and 4 m
   R L M M M M . R      D  drop pad, floor at 0: the quick way down
   R . M M M M L R      .  open: falling here is out of the arena
   R . M M M M . R
   R . . D . . . R      The arm turns around (0, 0) and reaches 18 m: up to 2 m
   R R R R R R R R      from the edge. Only the corners of the middle are safe.
```

- Middle: 4 x 4 pieces, x and y from -20 to 20. Ring: 28 pieces, the band from 30 to 40 m on all sides.
- Lift 1 is the cell with centre (-25, 5), lift 2 the cell with centre (25, -5). Each touches the middle on one side and the
  ring on the other.
- Place the centre at world position (-110, 245, 400) **(my call)**, the same area as the existing arenas. The out-of-bounds
  trigger is a copy of Grid's, moved so that its top is 15 m below the middle floor.
- **Drop pads:** one extra piece at (5, 25) and one at (-5, -25), against the middle and under the ring's inner edge. Driving
  off the ring there lands you 4 m lower. It hurts the car but is always possible; the lifts are the gentle way down.
  Jumping the open 10 m gap is a stunt, not a route.
- Going up is only possible with a lift.
- **Guard wall:** where a lift meets the ring, a flush concrete wall fills the ring side from floor 0 to 4 m, so a car on a
  rising lift cannot stick out under the ring and get crushed.
- **Spawns** (12): (±17, ±17), (±17, ±12) and (±12, ±17). All are outside the arm's reach, facing the centre.
- **Safe zones** (8): (10, 0), (0, 10), (-10, 0), (0, -10) in the middle, inside the arm's reach on purpose; and
  (-35, 15), (-35, -5), (35, -15), (35, 5) on the ring, all within 15 m of a lift. None on a lift. The server keeps picking
  them at random, as on every arena.

### The arm

- A solid bar, 1 m high with its underside 0.3 m above the floor, from 2 to 18 m from the centre. It turns counterclockwise.
- **Shape:** it bends backwards, so that its front face points 30 degrees outward. A car it hits slides out along it instead
  of being dragged round; in the test a straight arm dragged a car for more than a turn.
- A static pillar of 1.5 m radius stands in the centre, so nobody hides in the hub.
- **Speed:** 0.3 rad/s at the start (tip 5 m/s, a turn in 21 s), rising evenly to 0.55 rad/s (tip 10 m/s, a turn in 11 s)
  after 240 s, then constant.
- **It must really knock cars off.** At the final speed a parked car should slide over the edge. At the start speed it is
  mostly shoved to the edge, so early mistakes are survivable.
- It stands still, pointing to (0, -18), until the round starts.

### The lifts

- **Shape:** a closed block, 9.4 x 9.4 m with 0.3 m of space on every side, and 5 m deep. When it is up, its sides close
  off the space below, so no car can get under it. When it is down, the block hangs below the middle floor.
- **Movement:** 3 s down, 4 s going up, 3 s up, 4 s going down, with a soft start and stop. Top speed 1.6 m/s (the test had 1).
- The two lifts run half a cycle apart: when one is down, the other is up. Someone who just missed a lift waits 14 s and
  rides 4 s, which leaves 12 s of a safe zone's 30 s for driving. A lift holds about six cars, so there is a fight for it.
- Lift 1 starts down and lift 2 starts up. They stand still until the round starts.
- A car half on a lift tips off or is lifted at one side. That is part of the game.

## Rules during a round

- Parts appear together with the arena's obstacles, standing still in their start position, and disappear with them.
- They start moving at the "GO" moment and keep moving until the arena is removed.
- Someone who joins or reconnects during a round sees the parts in the right position within a few seconds.
- Dying, resetting, safe zones, scoring, crowns and spectating are unchanged. Resetting on a moving lift is allowed under the
  existing rule (below 20 km/h, outside the safe zone).
- `/sumo show` and "Show for editing" also show the parts, standing still.

## How it works

### Data

A new optional file per arena, `Server/Sumo/Data/arenas/<arena>/moving.json`. An arena without it has no moving parts.

```json
{ "parts": [
  { "type": "arm",  "position": [-110, 245, 400], "startAngle": -90, "speedStart": 0.3, "speedEnd": 0.55, "speedUpTime": 240 },
  { "type": "lift", "position": [-135, 250, 400], "travel": 4, "wait": 3, "move": 4, "phase": 0 },
  { "type": "lift", "position": [-85, 240, 400],  "travel": 4, "wait": 3, "move": 4, "phase": 7 }
] }
```

`position` is the floor level at the part's centre, `phase` the seconds a lift is ahead in its cycle. The server checks the file
when it reads it. With an invalid file it logs why and sends no parts. The parts travel inside the existing obstacles event as
an extra field, so obstacles and parts always arrive together. Saving obstacles from the World Editor leaves the file alone.

### Client

- **New extension `sumoMovers.lua`** (game side), loaded from Sumo's `modScript.lua`. It owns the clock, spawning and removing
  parts, and passing them their settings. `Sumo.lua` only calls it at the places where obstacles are spawned and removed;
  its main chunk is close to Lua's limit of 200 locals, so nothing else goes in there.
- **New vehicle extension `sumoMover.lua`**, loaded only into parts. Every physics step it computes where the part belongs
  and sets the lengths of stiff beams between fixed anchors and the part. Position depends only on the shared time.
- **Two new props** in `Client/vehicles`: `sumo_arm` and `sumo_lift`, with a visible model and materials that fit the
  industrial pieces: orange arm with dark stripes, blue lift with a yellow edge **(my call)**. The files are generated by a
  script kept in the repository, so sizes are easy to change.
- Parts cannot be entered, and tabbing through cars skips them. The camera stays where it was when parts spawn.

### Shared time

- Each client asks the server for its time twice a second for the first 10 s and every 5 s after that, and uses the answer
  with the shortest round trip of the last 20.
- One tick before GO, the server puts `movingStart` in the game state: the server time at which GO will happen. That gives the
  message a second to arrive, so every copy starts exactly at GO. Clients show GO when they receive `time == 1`, which the
  server sends at the end of its `time == 0` tick; `movingStart` must match that moment. Until a client has it, its parts
  stand still. Late joiners get it with the game state.

### When a PC cannot keep up

- A part that is behind catches up at no more than 1.5 times its normal speed, so it never jumps or slaps a car.
- **A lift always stays solid**, since cars may be riding it. It is never more than 4 m off, so it is back within about 3 s.
- **An arm more than a quarter turn behind** turns off its collision, moves to its place, and becomes solid again there as soon
  as no car is inside it. It keeps turning, so it never stays stuck in a car.
- What counts is what a player's own game shows: their car is moved by their own copy, as with everything else in BeamMP.

### Keeping BeamMP out of it

- While a part spawns, the client drops BeamMP's "new vehicle" message for it. Only that message, only during that spawn.
- **Safety net:** if a BeamMP update breaks this, the server recognises the prop names in `onVehicleSpawn`, refuses them, and
  turns that arena off until the server restarts, with a chat message to admins. The running round is stopped.
- Two BeamMP quirks from the test: its spawn function returns nothing, so take the id from `onVehicleSpawned`; and
  registering an event handler again keeps the old one, so remove it first.

### Removal

Parts are deleted when obstacles are removed, when another arena is shown, when the round ends and when leaving the server.
Spawning always deletes leftovers first.

## Checking that it works

Automatic, without the game (`tests/`, like `carStats_test.lua`): position as a function of time for both parts (start, end,
speeding up, lift phases, no jumps), and accepting and rejecting `moving.json`.

In the game, two clients with the test's 100 ms relay on a separate server:

| Check | Passes when |
|---|---|
| Same place for both players, PC keeping up | lift within 5 cm, arm tip within 30 cm, 95% of the time |
| Car driving, braking and turning on a moving lift | stays on it, no launches, other player sees it within 30 cm |
| Arm hits a parked car at (12, 0), 10 times at start speed | car is off the arm within a quarter turn, at least 9 times |
| The same, 10 times at end speed | car falls off the middle, at least 7 times |
| Car sticking out on each side of a rising lift | tips off or rides along, never stuck |
| Forced 2 s freeze of one client with a car on its lift | car is still on the lift afterwards |
| Driving off the ring onto a drop pad, 5 times | car can still drive, at least 4 times |
| Reaching a ring zone after just missing a lift | possible within 30 s |
| Car driven against and next to a raised lift | never gets under or into it |
| Reconnecting during a round | parts in the right place within 5 s |
| Three rounds in a row, and switching arenas | no parts left behind, no duplicates |
| Every existing arena, one start each | no new errors in the log |

Then Julian plays it with real people: does the arm feel fair, and is 30 s enough to reach the ring?
If it isn't, shorten the lifts' `wait` or remove ring zones; both are data changes.

## Order of work

1. Arm and lift with their final shapes, tested on the empty map. The bent arm and the closed lift are the unproven parts,
   so they come first; if the arm still drags cars or does not throw them off, its angle and speed change before anything else is built.
2. `sumoMovers.lua`, the shared time and `moving.json`, connected to Sumo's rounds.
3. The arena itself: pieces, spawns, safe zones.
4. The checks above, then a round with players.

## Left to the builder

Beam and weight values, file layout inside the props, exact event names, how models are generated, and how the code is split
within the two extensions.
