-- Tests for when the arrow keys work in the arena vote and vehicle selection (Client/lua/ge/extensions/Sumo.lua).
-- Run from the repository root with any Lua interpreter:
--   lua tests/selectorKeys_test.lua
local file = assert(io.open("Client/lua/ge/extensions/Sumo.lua", "rb"))
local source = file:read("*a"):gsub("\r\n", "\n")
file:close()
local part = assert(source:match("(M%.selectorShown = false\n.-)\nlocal function applySumoStageLayout"))

local pushed, menuOpen = 0, false
M = {}
function pushActionMapHighestPriority(map) assert(map == "SumoSelector"); pushed = pushed + 1 end
function popActionMap(map) assert(map == "SumoSelector"); pushed = pushed - 1 end
core_input_bindings = { getMenuActionMapEnabled = function() return menuOpen end }
assert((loadstring or load)(part))()

local function menu(open) menuOpen = open; M.onMenuActionMapEnabled(open) end
local function check(expected, what) assert(pushed == expected, what .. ": pushed " .. pushed .. " times") end

menu(true); menu(false); check(0, "no selection on screen")
M.setSelectorShown(true); M.setSelectorShown(true); check(1, "selection on screen")
menu(true); check(0, "game menu over the selection")
menu(false); check(1, "game menu closed again")
M.setSelectorShown(false); M.setSelectorShown(false); check(0, "selection gone")
menu(true); M.setSelectorShown(true); check(0, "selection opens behind a menu")
M.setSelectorShown(false); menu(false); check(0, "selection gone behind a menu")
print("selectorKeys: all tests passed")
