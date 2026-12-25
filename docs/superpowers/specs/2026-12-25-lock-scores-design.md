# Lock the scores when an event is over

Total scores go up after every round, forever. An admin must be able to end the event: the totals then stay the
final result while people keep playing.

## Behaviour
- "Lock scores" in the admin menu's Scores tab, or `/sumo scores lock` and `/sumo scores unlock`. Admins only.
- The totals freeze right away. A round that is still running is dropped too: what counts is whether the scores are
  locked when a round ends.
- Rounds are still played and won. The scoreboard shows the round points, the unchanged totals and a "Scores locked"
  note. New players are not added to the totals. The crowns stay with the locked totals.
- Everyone gets a news line when the scores are locked or unlocked.
- The lock survives server restarts and deploys (`Data/scoresLock.json`, next to `scores.json`). A file that can't be
  read counts as locked, because points that were added by mistake can't be taken out again.
- After unlocking, the totals continue from where they were. Dropped rounds are never added later.
- Car stats keep recording, they are about cars and not about the event.

Not included: resetting the totals for a new event.

## Approaches
- **Skip adding points while locked (chosen):** one check where a round is added to the totals.
- Save a copy of the final scores: the scoreboard and the crowns would keep moving.
- Turn scoring off: there would be no scoreboard at all.
