-- Tests for a controller in the spectator bar (Client/lua/ge/extensions/SumoGamepad.lua) and its bindings, and that the
-- ctrl+s menu has no controller buttons. Run from the repository root with Neovim: nvim -l tests/gamepadSpectate_test.lua
local stack, events, calls, menuOpen = {}, {}, {}, false
function pushActionMapHighestPriority(map) table.insert(stack, map) end
function popActionMap(map)
	for i = #stack, 1, -1 do if stack[i] == map then table.remove(stack, i) return end end
	error("popped " .. map .. " that was not pushed")
end
guihooks = { trigger = function(name, data) table.insert(events, { name = name, data = data }) end }
core_input_bindings = { devices = { keyboard0 = { "", "Keyboard", "00000000" } }, getMenuActionMapEnabled = function() return menuOpen end }
extensions = { Sumo = {
	sumoSpectateCycle = function(direction) table.insert(calls, "cycle " .. direction) end,
	sumoStopSpectating = function() table.insert(calls, "free") end,
} }

local M = dofile("Client/lua/ge/extensions/SumoGamepad.lua")
local function count() local n = 0 for _, m in ipairs(stack) do if m == "SumoSpectatePad" then n = n + 1 end end return n end
local function last(name) for i = #events, 1, -1 do if events[i].name == name then return events[i].data end end end
local function check(cond, what) assert(cond, what) end

-- the d-pad only works for the bar while it is shown and no menu of the game is open
M.onMenuActionMapEnabled(true); M.onMenuActionMapEnabled(false)
check(count() == 0, "nothing pushed without the bar")
M.onKey("next"); check(#calls == 0, "no keys without the bar")
M.setBarShown(true, false); M.setBarShown(true, false)
check(count() == 1, "pushed once with the bar shown")
check(last("sumoPadState").active == false, "keyboard only: no button hints")
menuOpen = true; M.onMenuActionMapEnabled(true); check(count() == 0, "game menu open")
menuOpen = false; M.onMenuActionMapEnabled(false); check(count() == 1, "game menu closed again")

-- left and right switch players, down goes back to the free camera only while following somebody
M.onKey("free"); check(#calls == 0, "already on the free camera")
check(last("sumoPadState").active == true, "a button press shows the hints")
M.onKey("next"); M.onKey("previous")
check(calls[1] == "cycle 1" and calls[2] == "cycle -1", "switch players")
M.setBarShown(true, true); check(count() == 1, "still pushed once while following")
M.onKey("free"); check(calls[3] == "free", "back to the free camera")

M.setBarShown(false, false); check(count() == 0, "popped when the bar goes")
M.setBarShown(false, false); check(count() == 0, "and only once")
M.onKey("next"); check(#calls == 3, "no keys after the bar went")

-- button hints when a controller is plugged in
M.padUsed = false
core_input_bindings.devices = { keyboard0 = {}, dinput0 = { "", "Wheel", "c24f046d" } }
check(M.padStyle() == nil, "a wheel is no controller")
core_input_bindings.devices.dinput1 = { "", "Wireless Controller", "09cc054c" }
check(M.padStyle() == "playstation", "a DualShock 4")
M.setBarShown(true, false); check(last("sumoPadState").active == true, "hints with a controller plugged in")
core_input_bindings.devices.xinput0 = { "", "Xbox", "02ea045e" }
check(M.padStyle() == "xbox", "an Xbox controller wins")
M.onExtensionUnloaded(); check(count() == 0, "popped on unload")

-- the bindings: only the d-pad, only in the bar's own map
local function read(path) local f = assert(io.open(path, "rb")) local s = f:read("*a") f:close() return s end
local actions = vim.json.decode(read("Client/lua/ge/extensions/core/input/actions/sumo_controls.json"))
local ours = {}
for name, action in pairs(actions) do
	check(not name:find("SumoMenuPad") and name ~= "ToggleSumoMenuPad", name .. ": the ctrl+s menu has no controller buttons")
	if name:find("^SumoSpectatePad") then
		check(action.actionMap == "SumoSpectatePad", name .. " in the SumoSpectatePad map")
		ours[name] = true
	end
end
for _, pad in ipairs({ "05c4054c", "09cc054c", "0ce6054c", "0df2054c", "0e5f054c", "sce_pad_standard", "xidevice" }) do
	local bound = {}
	for _, b in ipairs(vim.json.decode(read("Client/settings/inputmaps/" .. pad .. "_sumo_gamepad.json")).bindings) do
		check(ours[b.action], pad .. ": " .. b.action .. " is not a spectator bar action")
		check(b.control:find("^[ldr]pov$"), pad .. ": only the d-pad, " .. b.control)
		bound[b.action] = true
	end
	for name in pairs(ours) do check(bound[name], pad .. ": " .. name .. " bound") end
end
local menu = read("Client/ui/modules/apps/SumoMenu/app.js")
check(not menu:find("SumoGamepad") and not menu:find("sumoPad") and not menu:find("data%-pad"), "the ctrl+s menu has no controller code")
print("gamepadSpectate: all tests passed")
