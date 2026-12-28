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
check(last("sumoPadState") == nil, "no glyphs before the controller is used, also when one is plugged in")
menuOpen = true; M.onMenuActionMapEnabled(true); check(count() == 0, "game menu open")
menuOpen = false; M.onMenuActionMapEnabled(false); check(count() == 1, "game menu closed again")

-- left and right switch players, down goes back to the free camera only while following somebody
M.onKey("free"); check(#calls == 0, "already on the free camera")
check(last("sumoPadState").seconds == M.HINT_SECONDS, "a button press shows the glyphs for a while")
M.onKey("next"); M.onKey("previous")
check(calls[1] == "cycle 1" and calls[2] == "cycle -1", "switch players")
M.setBarShown(true, true); check(count() == 1, "still pushed once while following")
M.onKey("free"); check(calls[3] == "free", "back to the free camera")

M.setBarShown(false, false); check(count() == 0, "popped when the bar goes")
M.setBarShown(false, false); check(count() == 0, "and only once")
M.onKey("next"); check(#calls == 3, "no keys after the bar went")

local before = #events
M.setBarShown(true, false); M.onKey("next"); M.onKey("previous")
check(#events == before + 2, "every press keeps the glyphs up")
M.onExtensionUnloaded(); check(count() == 0, "popped on unload")

-- the left stick only flies the helicopter while there is one and no menu of the game is open
local function heli() local n = 0 for _, m in ipairs(stack) do if m == "SumoSpectateHeli" then n = n + 1 end end return n end
M.setBarShown(false, false)
M.onStick("right", 1); check(heli() == 0 and M.stick.right == 0, "the stick steers cars without a helicopter")
before = #events
M.setFlying(true); M.setFlying(true); check(heli() == 1 and count() == 0, "on once while it flies")
M.onStick("right", 0.5); M.onStick("up", -1)
check(M.stick.right == 0.5 and M.stick.up == -1, "passes the stick on")
check(#events == before, "shows nothing on the screen")
menuOpen = true; M.onMenuActionMapEnabled(true); check(heli() == 0 and M.stick.right == 0 and M.stick.up == 0, "a menu lets go of the stick")
menuOpen = false; M.onMenuActionMapEnabled(false); check(heli() == 1, "and gives it back")
M.onStick("right", 1); M.setFlying(false); check(heli() == 0 and M.stick.right == 0, "off when the helicopter is gone")
M.setFlying(true); M.onExtensionUnloaded(); check(heli() == 0, "the stick is free on unload")

-- the bindings: the d-pad in the bar's own map, the left stick in the helicopter's
local function read(path) local f = assert(io.open(path, "rb")) local s = f:read("*a") f:close() return s end
local actions = vim.json.decode(read("Client/lua/ge/extensions/core/input/actions/sumo_controls.json"))
local ours = {}
for name, action in pairs(actions) do
	check(not name:find("SumoMenuPad") and name ~= "ToggleSumoMenuPad", name .. ": the ctrl+s menu has no controller buttons")
	if name:find("^SumoSpectatePad") then
		check(action.actionMap == "SumoSpectatePad", name .. " in the SumoSpectatePad map")
		ours[name] = "^[ldr]pov$"
	end
	if name:find("^SumoSpectateHeli") then
		check(action.actionMap == "SumoSpectateHeli" and action.isCentered, name .. " in the SumoSpectateHeli map")
		ours[name] = name:find("Turn") and "^thumblx$" or "^thumbly$"
	end
end
for _, pad in ipairs({ "05c4054c", "09cc054c", "0ce6054c", "0df2054c", "0e5f054c", "sce_pad_standard", "xidevice" }) do
	local bound = {}
	for _, b in ipairs(vim.json.decode(read("Client/settings/inputmaps/" .. pad .. "_sumo_gamepad.json")).bindings) do
		check(ours[b.action], pad .. ": " .. b.action .. " is not a spectator bar action")
		local control = b.control:gsub("^([xy])axis$", "thumbl%1")
		check(control:find(ours[b.action]), pad .. ": only the d-pad and the left stick, " .. b.control)
		check((b.isInverted == true) == (b.control == "yaxis"), pad .. ": up is up")
		bound[b.action] = true
	end
	for name in pairs(ours) do check(bound[name], pad .. ": " .. name .. " bound") end
end
local menu = read("Client/ui/modules/apps/SumoMenu/app.js")
check(not menu:find("SumoGamepad") and not menu:find("sumoPad") and not menu:find("data%-pad"), "the ctrl+s menu has no controller code")
print("gamepadSpectate: all tests passed")
