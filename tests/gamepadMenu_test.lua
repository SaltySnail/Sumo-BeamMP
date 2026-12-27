-- Tests for a controller in the ctrl+s menu (Client/lua/ge/extensions/SumoGamepad.lua) and its bindings.
-- Run from the repository root with Neovim: nvim -l tests/gamepadMenu_test.lua
local stack, events, toggles, closes, menuOpen = {}, {}, 0, 0, false
function pushActionMapHighestPriority(map) table.insert(stack, map) end
function popActionMap(map)
	for i = #stack, 1, -1 do if stack[i] == map then table.remove(stack, i) return end end
	error("popped " .. map .. " that was not pushed")
end
guihooks = { trigger = function(name, data) table.insert(events, { name = name, data = data }) end }
core_input_bindings = { devices = { keyboard0 = { "", "Keyboard", "00000000" } }, getMenuActionMapEnabled = function() return menuOpen end }
local Sumo = { selectorKeysOn = false }
function Sumo.onToggleSumoMenu() toggles = toggles + 1 end
function Sumo.closeSumoMenu() closes = closes + 1 end
extensions = { Sumo = Sumo }

local M = dofile("Client/lua/ge/extensions/SumoGamepad.lua")
local function count(map) local n = 0 for _, m in ipairs(stack) do if m == map then n = n + 1 end end return n end
local function last(name) for i = #events, 1, -1 do if events[i].name == name then return events[i].data end end end
local function check(cond, what) assert(cond, what) end

-- the buttons only take over while the menu is open and no menu of the game is
M.onMenuActionMapEnabled(true); M.onMenuActionMapEnabled(false)
check(count("SumoMenuPad") == 0, "nothing pushed without the menu")
M.onKey("down"); check(last("sumoPadKey") == nil, "no keys without the menu")
M.onOpenButton(); check(toggles == 1, "L3 toggles the menu")
M.setMenuShown(true); M.setMenuShown(true)
check(count("SumoMenuPad") == 1, "pushed once with the menu open")
check(last("sumoPadState").active == true and last("sumoPadState").style == "xbox", "opened with the controller: hints on")
menuOpen = true; M.onMenuActionMapEnabled(true); check(count("SumoMenuPad") == 0, "game menu over the Sumo menu")
menuOpen = false; M.onMenuActionMapEnabled(false); check(count("SumoMenuPad") == 1, "game menu closed again")

-- the arena vote's map pushed on top while the menu is open: ours goes on top again
table.insert(stack, "SumoSelector"); Sumo.selectorKeysOn = true
M.onUpdate()
check(stack[#stack] == "SumoMenuPad" and count("SumoMenuPad") == 1, "back on top of the arena vote")
M.onUpdate(); check(#stack == 2, "only once")
table.remove(stack, 1); Sumo.selectorKeysOn = false; M.onUpdate()
check(count("SumoMenuPad") == 1, "kept when the arena vote ends")

-- keys go to the menu, B closes it
M.onKey("right"); check(last("sumoPadKey") == "right", "d-pad to the menu")
M.onKey("select"); check(last("sumoPadKey") == "select", "A to the menu")
M.onKey("back"); check(closes == 1 and last("sumoPadKey") == "select", "B closes the menu")

-- the stick: one step each time it goes past half way
local before = #events
M.onStick(0.2); M.onStick(0.6); M.onStick(0.9); M.onStick(0.4); M.onStick(0.8)
check(#events == before + 1 and last("sumoPadKey") == "previous", "up once, held")
M.onStick(0.1); M.onStick(0.7); check(last("sumoPadKey") == "previous" and #events == before + 2, "up again after letting go")
M.onStick(-0.9); check(last("sumoPadKey") == "next", "straight to down")

-- the mouse hides the hints, a button shows them again
M.setMouseUsed(); check(last("sumoPadState").active == false, "mouse: hints off")
before = #events; M.setMouseUsed(); check(#events == before, "only once")
M.onKey("up"); check(last("sumoPadState").active == true, "controller again: hints on")

M.setMenuShown(false); check(count("SumoMenuPad") == 0, "popped when the menu closes")
M.setMenuShown(false); check(count("SumoMenuPad") == 0, "and only once")
M.onKey("down"); check(last("sumoPadKey") == "up", "no keys after closing")

-- button names
core_input_bindings.devices = { keyboard0 = {}, ["dinput0"] = { "", "Wireless Controller", "09cc054c" } }
check(M.padStyle() == "playstation", "a DualShock 4")
core_input_bindings.devices.xinput0 = { "", "Xbox", "02ea045e" }
check(M.padStyle() == "xbox", "an Xbox controller wins")
core_input_bindings.devices = { keyboard0 = {}, ["dinput1"] = { "", "Wheel", "c24f046d" } }
check(M.padStyle() == "xbox", "a wheel is no PlayStation controller")

M.setMenuShown(true); M.onExtensionUnloaded(); check(count("SumoMenuPad") == 0, "popped on unload")

-- the bindings: every action exists, the menu ones are in their own map, and no default driving button is taken
local function read(path) local f = assert(io.open(path, "rb")) local s = f:read("*a") f:close() return vim.json.decode(s) end
local actions = read("Client/lua/ge/extensions/core/input/actions/sumo_controls.json")
local pads = { "05c4054c", "09cc054c", "0ce6054c", "0df2054c", "0e5f054c", "sce_pad_standard", "xidevice" }
for name, action in pairs(actions) do
	if name:find("^SumoMenuPad") then
		check(action.actionMap == "SumoMenuPad", name .. " in the SumoMenuPad map")
		check(action.onDown or action.onChange, name .. " does something")
	end
end
check(actions.ToggleSumoMenuPad.actionMap == nil, "L3 always works")
for _, pad in ipairs(pads) do
	local bound = {}
	for _, b in ipairs(read("Client/settings/inputmaps/" .. pad .. "_sumo_gamepad.json").bindings) do
		check(actions[b.action], pad .. ": unknown action " .. b.action)
		bound[b.action] = b.control
		if b.action == "ToggleSumoMenuPad" then
			-- the left stick click: not used by the game's default inputmaps (xidevice.json, 05c4054c.json, ...)
			check(b.control == (pad == "xidevice" and "btn_lt" or "button10"), pad .. ": L3 opens the menu")
		end
	end
	for name in pairs(actions) do
		if name:find("^SumoMenuPad") and name ~= "SumoMenuPadStick" then check(bound[name], pad .. ": " .. name .. " bound") end
	end
end
print("gamepadMenu: all tests passed")
