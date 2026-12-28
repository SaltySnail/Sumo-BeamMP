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
M.padUsed = false -- a button of the bar was pressed, shows the button hints even when the controller isn't recognized

local function sumo() return extensions and extensions.Sumo end

local function gameMenuOpen()
	return core_input_bindings ~= nil and core_input_bindings.getMenuActionMapEnabled ~= nil
		and core_input_bindings.getMenuActionMapEnabled() == true
end

-- Which controller is plugged in: "xbox", "playstation" or nil (only keyboard, mouse, wheels and such)
function M.padStyle()
	local sony = false
	for device, info in pairs(core_input_bindings and core_input_bindings.devices or {}) do
		if tostring(device):find("^xinput") then return "xbox" end
		local pidvid = type(info) == "table" and tostring(info[3] or ""):lower() or ""
		if pidvid:sub(-4) == "054c" or tostring(device):find("^sce_pad") then sony = true end
	end
	return sony and "playstation" or nil
end

function M.sendState()
	local style = M.padStyle()
	if guihooks then guihooks.trigger('sumoPadState', {active = style ~= nil or M.padUsed, style = style or "xbox"}) end
end

function M.update(menuOpen)
	local on = M.barShown and not menuOpen
	if on == M.keysOn then return end
	M.keysOn = on
	if on then pushActionMapHighestPriority(M.MAP) else popActionMap(M.MAP) end
end

-- Called by the SumoStages app when the spectator bar comes and goes, and when it starts or stops following somebody
function M.setBarShown(shown, spectating)
	local wasShown = M.barShown
	M.barShown = shown == true
	M.spectating = M.barShown and spectating == true
	M.update(gameMenuOpen())
	if M.barShown and not wasShown then M.sendState() end
end

function M.requestState() M.sendState() end

-- previous, next or free
function M.onKey(key)
	if not M.barShown then return end
	local s = sumo()
	if not s then return end
	if not M.padUsed then
		M.padUsed = true
		M.sendState()
	end
	if key == "previous" and s.sumoSpectateCycle then s.sumoSpectateCycle(-1)
	elseif key == "next" and s.sumoSpectateCycle then s.sumoSpectateCycle(1)
	elseif key == "free" and M.spectating and s.sumoStopSpectating then s.sumoStopSpectating() end
end

function M.onMenuActionMapEnabled(enabled) -- game hook: a menu of the game opened or closed
	M.update(enabled == true)
end

function M.onDeviceChanged() -- game hook: a controller was plugged in or out
	if M.barShown then M.sendState() end
end

function M.onExtensionUnloaded()
	if M.keysOn then popActionMap(M.MAP) end
	M.keysOn = false
end

return M
