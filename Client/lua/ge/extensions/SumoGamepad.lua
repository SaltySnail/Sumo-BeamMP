-- A game controller in the spectator bar at the bottom of the screen (ui/modules/apps/SumoStages, shown during a round
-- to players that are eliminated or not playing): d-pad left and right spectate the previous and next player that is
-- still alive, d-pad down goes back to the free camera.
-- The buttons are in the SumoSpectatePad action map (core/input/actions/sumo_controls.json, bound in
-- settings/inputmaps/*_sumo_gamepad.json), which is only on while the bar is shown and no menu of the game is open, like
-- the SumoSelector map of the arena vote and vehicle selection (Sumo.lua). Otherwise the d-pad works as usual.
-- The left stick flies the spectator helicopter around the car it follows (sumoHeli.steerByHand in Sumo.lua). It has an
-- action map of its own, only on while that helicopter flies: otherwise the stick still steers a car.
-- The ctrl+s menu has no controller buttons on purpose.
-- Kept out of Sumo.lua, which is close to Lua's limit of 200 local variables.
-- Tests: tests/gamepadSpectate_test.lua and tests/gamepadSpectate_test.js
local M = {}

M.MAP = "SumoSpectatePad"
M.barShown = false -- the spectator bar is on the screen
M.spectating = false -- following a player, not the free camera
M.keysOn = false -- the action map is pushed
M.HELI_MAP = "SumoSpectateHeli"
M.flying = false -- the spectator helicopter follows a car
M.stickOn = false -- its action map is pushed
M.stick = { right = 0, up = 0 } -- the left stick, -1 to 1
M.HINT_SECONDS = 8 -- how long the bar shows its small d-pad glyphs after a press (the mouse or a key hides them sooner)

local function sumo() return extensions and extensions.Sumo end

local function gameMenuOpen()
	return core_input_bindings ~= nil and core_input_bindings.getMenuActionMapEnabled ~= nil
		and core_input_bindings.getMenuActionMapEnabled() == true
end

function M.update(menuOpen)
	local stickOn = M.flying and not menuOpen
	if stickOn ~= M.stickOn then
		M.stickOn = stickOn
		M.stick.right, M.stick.up = 0, 0 -- letting go isn't reported once the map is off
		if stickOn then pushActionMapHighestPriority(M.HELI_MAP) else popActionMap(M.HELI_MAP) end
	end
	local on = M.barShown and not menuOpen
	if on == M.keysOn then return end
	M.keysOn = on
	if on then pushActionMapHighestPriority(M.MAP) else popActionMap(M.MAP) end
end

-- Called by the SumoStages app when the spectator bar comes and goes, and when it starts or stops following somebody
function M.setBarShown(shown, spectating)
	M.barShown = shown == true
	M.spectating = M.barShown and spectating == true
	M.update(gameMenuOpen())
end

function M.setFlying(flying) -- called by Sumo.lua every frame
	flying = flying == true
	if flying == M.flying then return end
	M.flying = flying
	M.update(gameMenuOpen())
end

function M.onStick(axis, value)
	if M.stickOn then M.stick[axis] = tonumber(value) or 0 end
end

-- previous, next or free
function M.onKey(key)
	if not M.barShown then return end
	local s = sumo()
	if not s then return end
	if guihooks then guihooks.trigger('sumoPadState', {seconds = M.HINT_SECONDS}) end -- the controller is in use
	if key == "previous" and s.sumoSpectateCycle then s.sumoSpectateCycle(-1)
	elseif key == "next" and s.sumoSpectateCycle then s.sumoSpectateCycle(1)
	elseif key == "free" and M.spectating and s.sumoStopSpectating then s.sumoStopSpectating() end
end

function M.onMenuActionMapEnabled(enabled) -- game hook: a menu of the game opened or closed
	M.update(enabled == true)
end

function M.onExtensionUnloaded()
	if M.keysOn then popActionMap(M.MAP) end
	M.keysOn = false
	if M.stickOn then popActionMap(M.HELI_MAP) end
	M.stickOn = false
end

return M
