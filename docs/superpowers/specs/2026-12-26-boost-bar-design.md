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

- Status: charging, ready with the player's button, boosting, cooldown, let go.
- The hint below says how to charge (from the car's settings, so new boost cars work by themselves) or how to use it.
- Only for the player's own car. Hidden without boost, and with the other apps (alt+u).

## Approaches

- **Script of our own that reads the boost controller from outside (picked).** The car pack ships its own `ab3.lua`
  and the game loads only one copy, so the state is read with `debug.getupvalue` in whichever copy is loaded.
- Sending the state from `ab3.lua`: simpler, but breaks when the car pack's copy is loaded.
- Restyling the ring button: no room for charges, hints or a red zone.

It is loaded like the status bar and not as a UI app: between rounds players have their own app layout.

## Parts

- `Client/lua/vehicle/extensions/auto/SumoBoostState.lua`: reads the state 20 times a second, hides the ring buttons.
- `Client/lua/ge/extensions/SumoBoostBar.lua`: own cars only, adds the bound button, loads and calls the script.
- `Client/ui/modules/sumoBoostBar/sumoBoostBar.js`: texts and drawing.
- If the controller can't be read (a very different `ab3`), the ring button stays and there is no bar.

## Not included

Changes to how the boosts work, other players' boost, and jato.
