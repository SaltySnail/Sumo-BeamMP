# Boost bar

A bar at the bottom centre that shows which boost the car has, how it charges and whether it can fire. It replaces
the small ring button (no icon, "Afterburner" tooltip) in the game's powertrain app. Approved in chat on 2026-12-26.

| Kind | Settings of `ab3` | Bar |
|---|---|---|
| One shot | `multitank` 1 | one tank, fires when full |
| Burn | `multitank` 0 | one tank with a mark at `burnTax`, the minimum to fire |
| Double/Triple/N charge | `multitank` 2+ | one cell per charge |
| Overheat | `motorstorm` | fills with heat, the last part is the red zone (`critTime`), then "Let go!" and a countdown |
| Nitrous | the game's own N2O | what is left in the bottle, off / armed |

- Only for the player's own car. Hidden without boost, and with the other apps (alt+u).

## Look (changed on 2026-12-27, after playing with it)

The first version was a wide bar with sentences. It jumped above the chat on narrower screens, right onto the reset
prompt, and it had to be read. Now it is a flame gauge:

- One flame that grows and gets hotter in four stages, with the stages below it. Burn: the first stage is what it takes
  to fire. Overheat: the last stage is the red zone. Boosts with more charges have a flame for each instead.
- Sparks while charging, a pulsing glow when ready, a flare and a shock wave when it fires, blue-grey while cooling
  down, red and shaking in the red zone, ash when blown up. Nitrous burns blue.
- Text: the player's button when it does something, and the name of the boost ("Let go!" / "Blown up" instead of it).
- Always at the bottom centre, it never moves. The highest it gets is well below the reset prompt (190 px). In a layout
  of the player's own where they do overlap, the gauge fades out while the prompt is there.

## Approaches

- **Script of our own that reads the boost controller from outside (picked).** The car pack ships its own `ab3.lua`
  and the game loads only one copy, so the state is read with `debug.getupvalue` in whichever copy is loaded.
- Sending the state from `ab3.lua`: simpler, but breaks when the car pack's copy is loaded.
- Restyling the ring button: no room for charges, hints or a red zone.

It is loaded like the status bar and not as a UI app: between rounds players have their own app layout.

## Parts

- `Client/lua/vehicle/extensions/auto/SumoBoostState.lua`: reads the state 20 times a second, hides the ring buttons.
- `Client/lua/ge/extensions/SumoBoostBar.lua`: own cars only, adds the bound button, loads and calls the script.
- `Client/ui/modules/sumoBoostBar/sumoBoostBar.js`: what to draw, and the drawing.
- If the controller can't be read (a very different `ab3`), the ring button stays and there is no bar.

## Not included

Changes to how the boosts work, other players' boost, and jato.
