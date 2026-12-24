# Boost button prompt

**Why:** the afterburner (`togglePABoost`) is only bound to B on the keyboard. Controller and wheel players have no
button for it and nothing tells them.

**What:** a popup that lets them press the button they want, saved as a normal BeamNG binding.

- Shows when any car on the server has the `ab3` controller, the most recently used device is not a keyboard or
  mouse, and that device has no boost button. Never while the player is alive in a round.
- Only buttons and the d-pad of that device count, not axes. Esc or 10 seconds without a press cancels.
- A button that already does something while driving is only used after "Use it anyway".
- "Not now" hides it until the player rejoins. "Don't ask again" is saved per device (vendor/product id) in
  `settings/sumoBoostPrompt.json`.

**Approaches:** (1) own popup that listens for the button: picked. (2) Open the game's Controls menu: less work, but
players have to find the action, and Sumo closes menus during rounds. (3) A default button for everyone: clashes with
existing controls.

**Parts**
- `Client/lua/ge/extensions/SumoBoostPrompt.lua`: when to ask, listening on/off, saving. Holds all state.
- `Client/ui/modules/sumoBoostPrompt/sumoBoostPrompt.js`: draws the popup and turns raw input into one button.
- `Sumo.lua`: `isSumoPlayerInRound()`.

Listening turns the game's normal controls off, so the Lua side always turns them back on: on a pick, cancel, timeout,
round start, UI reload, leaving the map and unload.
