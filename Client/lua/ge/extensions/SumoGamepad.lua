-- A game controller in the spectator bar at the bottom of the screen (ui/modules/apps/SumoStages, shown during a round
-- to players that are eliminated or not playing): d-pad left and right spectate the previous and next player that is
-- still alive, d-pad down goes back to the free camera.
-- The buttons are in the SumoSpectatePad action map (core/input/actions/sumo_controls.json, bound in
-- settings/inputmaps/*_sumo_gamepad.json), which is only on while the bar is shown and no menu of the game is open, like
-- the SumoSelector map of the arena vote and vehicle selection (Sumo.lua). Otherwise the d-pad works as usual.
-- The ctrl+s menu has no controller buttons on purpose.
-- Kept out of Sumo.lua, which is close to Lua's limit of 200 local variables.
-- Tests: tests/gamepadSpectate_test.lua and tests/gamepadSpectate_test.js
local M = {}

M.MAP = "SumoSpectatePad"
M.barShown = false -- the spectator bar is on the screen
M.spectating = false -- following a player, not the free camera
M.keysOn = false -- the action map is pushed
M.HINT_SECONDS = 8 -- how long the bar shows its small d-pad glyphs after a press (the mouse or a key hides them sooner)

local function sumo() return extensions and extensions.Sumo end

local function gameMenuOpen()
	return core_input_bindings ~= nil and core_input_bindings.getMenuActionMapEnabled ~= nil
		and core_input_bindings.getMenuActionMapEnabled() == true
end

function M.update(menuOpen)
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
end

return M
