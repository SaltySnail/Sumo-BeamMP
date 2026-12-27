-- A game controller in the ctrl+s menu (ui/modules/apps/SumoMenu), so you can spectate without mouse or keyboard:
-- the left stick click (L3) opens and closes the menu, the d-pad moves the highlight (the left stick up and down goes
-- through everything one by one), A/Cross picks the highlighted player or button and B/Circle closes the menu.
-- The buttons are in the SumoMenuPad action map (core/input/actions/sumo_controls.json, bound in
-- settings/inputmaps/*_sumo_gamepad.json), which is only on while the menu is open and no menu of the game is, like the
-- SumoSelector map of the arena vote and vehicle selection (Sumo.lua). Otherwise the buttons drive the car as usual.
-- Kept out of Sumo.lua, which is close to Lua's limit of 200 local variables.
-- Tests: tests/gamepadMenu_test.lua and tests/gamepadMenu_test.js
local M = {}

M.MAP = "SumoMenuPad"
M.menuShown = false -- the SumoMenu app is on the screen
M.keysOn = false -- the action map is pushed
M.selectorWasOn = false -- the arena vote's map, pushed after ours, would take the d-pad and A
M.padInUse = false -- the last thing that worked the menu was the controller, shows the button hints
M.stick = 0 -- the left stick's direction: 1 up, -1 down, 0 near the middle

local function sumo() return extensions and extensions.Sumo end

local function gameMenuOpen()
	return core_input_bindings ~= nil and core_input_bindings.getMenuActionMapEnabled ~= nil
		and core_input_bindings.getMenuActionMapEnabled() == true
end

-- "playstation" when a Sony controller is plugged in and no Xbox one is, otherwise "xbox": which button names to show
function M.padStyle()
	local sony = false
	for device, info in pairs(core_input_bindings and core_input_bindings.devices or {}) do
		if tostring(device):find("^xinput") then return "xbox" end
		local pidvid = type(info) == "table" and tostring(info[3] or ""):lower() or ""
		if pidvid:sub(-4) == "054c" or tostring(device):find("^sce_pad") then sony = true end
	end
	return sony and "playstation" or "xbox"
end

function M.sendState()
	if guihooks then guihooks.trigger('sumoPadState', {active = M.padInUse, style = M.padStyle()}) end
end

-- Pushes or pops the action map. Pushed again when the arena vote's map came on top of it while the menu was open.
function M.update(menuOpen)
	local on = M.menuShown and not menuOpen
	local s = sumo()
	local selectorOn = s ~= nil and s.selectorKeysOn == true
	if on == M.keysOn and not (on and selectorOn and not M.selectorWasOn) then
		M.selectorWasOn = selectorOn
		return
	end
	if M.keysOn then popActionMap(M.MAP) end
	if on then pushActionMapHighestPriority(M.MAP) end
	M.keysOn = on
	M.selectorWasOn = selectorOn
end

function M.setMenuShown(shown) -- called by the SumoMenu app when it opens and closes
	M.menuShown = shown == true
	if not M.menuShown then M.stick = 0 end
	M.update(gameMenuOpen())
	if M.menuShown then M.sendState() end
end

function M.setMouseUsed() -- the SumoMenu app saw the mouse move: hide the button hints until the controller is used again
	if not M.padInUse then return end
	M.padInUse = false
	M.sendState()
end

function M.requestState() M.sendState() end

-- L3: opens and closes the ctrl+s menu
function M.onOpenButton()
	local s = sumo()
	if not s or not s.onToggleSumoMenu then return end
	M.padInUse = true
	s.onToggleSumoMenu()
	M.sendState()
end

-- up, down, left, right, next, previous, select or back
function M.onKey(key)
	if not M.menuShown then return end
	local wasInUse = M.padInUse
	M.padInUse = true
	if not wasInUse then M.sendState() end
	if key == "back" then
		local s = sumo()
		if s and s.closeSumoMenu then s.closeSumoMenu() end
		return
	end
	if guihooks then guihooks.trigger('sumoPadKey', key) end
end

-- The left stick up and down, -1 to 1: one step each time it's pushed past half way, again after it went back
function M.onStick(value)
	value = tonumber(value) or 0
	if math.abs(value) < 0.3 then M.stick = 0 return end
	if math.abs(value) < 0.5 then return end
	local direction = value > 0 and 1 or -1
	if direction == M.stick then return end
	M.stick = direction
	M.onKey(direction > 0 and "previous" or "next")
end

function M.onMenuActionMapEnabled(enabled) -- game hook: a menu of the game opened or closed
	M.update(enabled == true)
end

function M.onUpdate()
	if M.keysOn then M.update(false) end -- only does something when the arena vote's map came on top
end

function M.onExtensionUnloaded()
	if M.keysOn then popActionMap(M.MAP) end
	M.keysOn = false
end

return M
