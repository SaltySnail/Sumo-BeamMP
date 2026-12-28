# Moving Arena (Carousel) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The arena `Carousel`, with a sweeping arm and two lifts that every client simulates itself on a shared clock.

**Architecture:** A pure Lua file turns time into a position. A vehicle extension puts the prop there by setting beam lengths
between fixed anchors and the prop. A game-side extension keeps the clock and spawns the props, hidden from BeamMP. The server
reads `moving.json` and sends it along with the obstacles.

**Tech Stack:** BeamNG 0.41 Lua and jbeam, BeamMP 3.9, Python for generating files, `nvim -l` for tests.

**Spec:** `docs/superpowers/specs/2026-12-26-moving-arena-design.md`

## Global Constraints

- Branch `claude/carousel-arena`, from `claude/test-combined`. Commit freely; never push or deploy; never touch the main server.
- No new top-level locals in `Client/lua/ge/extensions/Sumo.lua` (195 of 200 used).
- Existing arenas behave exactly as before: without `moving.json` nothing changes.
- Parts are never player cars: not for scores, crowns, spectating, ghosts, the Helicam or the referee.
- Differences from the spec, because the combined branch changed since: arenas now hang in the dojo hall, whose floor is at 400 m,
  so the centre is (-106.7, 230.6, 435) like the newer arenas. The hall is dark, so the arena brings its own lights.
- The start time travels in its own event and with the obstacles, not in the game state (the spec leaves event names open).

## Review Focus

- Somebody joins, or an admin saves obstacles, halfway a round: parts must appear where they are now, not at their start.
- A broken or half-written `moving.json`: arena without parts and a log line, never a Lua error in the round loop.
- Two obstacle messages in quick succession: one set of parts, no leftovers.
- A car stands where the arm wants to become solid: it waits, and keeps turning.
- A round without `moving.json` right after one with it: no parts and no pings.

## Tasks

### Task 1: Path of the parts

**Files:** Create `Client/lua/common/sumoMoverPath.lua`; Test `tests/moverPath_test.lua`

**Produces:** `path.arm(part, t) -> angle, speed` (radians from +x, counterclockwise; rad/s), `path.lift(part, t) -> height, speed`
(m above `position`), `path.follow(state, target, speed, dt) -> state` (at most 1.5 times `max(speed, slowest)`).
`t` is seconds since the start; nil or negative means standing still at the start.

- [ ] Tests: arm at t=0 is -90 degrees; speed 0.3 at 0, 0.55 at 240 and after; angle equals the summed speed within 0.001. Lift
  with phase 0 is at 0 for 0-3 s, 4 at 7-10 s, 0 at 14 s; phase 7 starts at 4; steps of 0.01 s never move more than 0.0158 m.
  Standing still for nil and -5. `follow` never moves faster than 1.5 times and never overshoots.
- [ ] Run and see it fail, implement, run and see it pass, commit.

### Task 2: The props and their drive

**Files:** Create `tools/carousel/build_parts.py`, `Client/vehicles/sumo_arm/*`, `Client/vehicles/sumo_lift/*`,
`Client/lua/vehicle/extensions/sumoMover.lua`; Test `tests/moverDrive_test.lua`

**Produces:** `sumoMover.setup(partJson)`, `sumoMover.setClock(offset)`, `sumoMover.setStart(serverTime or nil)`,
`sumoMover.setSolid(bool)`. Asks for solidity with `SumoMovers.wantsSolid(id, angle)`.

- [ ] Tests, with a fake `obj`: every beam gets the exact distance for the target pose; nothing is set while standing still; a
  lift is never made a ghost; an arm more than a quarter turn behind is, and only `setSolid(true)` ends that.
- [ ] Implement and pass. In the game, on an empty map with one client: parked car at (12, 0) hit 10 times at both speeds, and a
  car driving, braking and turning on a moving lift. Adjust the arm's angle, grip or speed until the spec's numbers are met.
- [ ] Commit.

### Task 3: Server side

**Files:** Create `Server/Sumo/SumoMovers.lua`; Modify `Server/Sumo/Sumo.lua`; Test `tests/moversServer_test.lua`

**Produces:** `SumoMovers.check(decoded) -> parts or nil, reason`, `SumoMovers.isPart(spawnData) -> bool`. Obstacle messages get
`movers = {parts = ..., start = serverTime or nil}`. Events: `sumoMoverPing` / `sumoMoverPong` ("sent;server"), `sumoMoversStart`.

- [ ] Tests: Carousel's file passes; unknown type, missing or text position, zero `move`, 9 parts, a non-table and nil are refused
  with a reason; `isPart` is true for both props and false for `covet`.
- [ ] Implement. The start is sent in the tick that begins at `time == -1`, one second ahead. Refuse the props in
  `onVehicleSpawn`, stop the round, and skip arenas with parts until the restart. All existing tests still pass. Commit.

### Task 4: Client side

**Files:** Create `Client/lua/ge/extensions/SumoMovers.lua`; Modify `modScript.lua`, `Sumo.lua` (spawn and remove obstacles),
`SumoWitness.lua`; Test `tests/movers_test.lua`

**Consumes:** Tasks 1-3. **Produces:** `SumoMovers.show(movers)`, `SumoMovers.clear()`, `SumoMovers.isPart(gameVehicleID)`.

- [ ] Tests, with fakes: `show` twice leaves one set; only our own "Os" packet is dropped; the sample with the shortest round trip
  wins; no pings without parts; `clear` deletes everything. A car touching a part gives no ghost report.
- [ ] Implement, pass, commit.

### Task 5: The arena

**Files:** Create `tools/carousel/build_arena.py`, `Server/Sumo/Data/arenas/Carousel/{obstacles.prefab,moving}.json`,
`picture.jpg`; Modify `arenas.json`, `README.md`; Test `tests/carousel_test.lua`

- [ ] Tests: 12 spawns outside 18 m from the centre, 8 goals with none on a lift, all in bounds; 13 m below the floor is out; the
  hall's limits; models exist; other arenas in `arenas.json` unchanged.
- [ ] Implement, look at it in the game, take the picture, commit.

### Task 6: Checks in the game

- [ ] The spec's table with two clients and the 100 ms relay on my own server; the referee's log stays empty.
- [ ] Fresh review of the whole branch, fix what it finds, report what to test and what to add on the server.
