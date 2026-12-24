# Safezone time per arena

**Why:** arenas differ in size, so 30 seconds per safezone doesn't suit all of them. The timer circle, the alarm
and the arrow each assumed a fixed length and had to agree by luck.

**Goals**
- Each arena has one safezone time, 10-120 whole seconds. Arenas without one use 30 and play exactly as before.
- Admins set it in the arena editor (or `/sumo safezone time <arena> <seconds>`). Saving goals and spawns keeps it.
- Circle, alarm and arrow all read one countdown that follows the server's clock.
- Safezones shrink with elapsed time (x0.7 per 30 s), so short safezones don't shrink to nothing.
- The Sumo menu shows the arena's time.

**Non-goals:** a time per goal, changing points or round length, putting players who join mid-round
in the round.

**Approaches:** (1) one time per arena, *picked*: one number to tune and players can learn it. (2) a time per goal: more
precise, but 6-13 numbers per arena and an uneven pace.

**How**
- `arenas.json`: optional `safezoneTime` per arena.
- Server: `gameState.safezoneLength` is fixed for the round at setup, so edits apply from the next round.
  `gameState.safezoneEndTime` is the game time at which the current safezone closes.
- Clients spawn a goal with the `goalScale` they got *before* the spawn, so the server publishes the next safezone's
  scale: `0.7 ^ (safezoneEndTime / 30)`.
- Client: `safezoneEndTime - time` is set against the local clock for every new safezone, and again when it drifts
  more than half a second.
- Players who join mid-round get only the countdown (`watchSumoRound`), not `gameRunning`, which would close their menus and
  apply the round's rules to them. Their screen switches to the Sumo layout after the welcome screen and join prompt.
- Tests: `tests/safezoneTime_test.lua` (server), `tests/safezoneTimer_test.lua` (client).
