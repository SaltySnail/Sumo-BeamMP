-- Tests for cars that disappear in a reverse gravity zone (Client/lua/ge/extensions/Sumo.lua): deleted, replaced or
-- their player left. The zone still reports that they left, which must not crash or leave the camera stuck.
-- Run from the repository root with LuaJIT (what the game uses), for example with Neovim:
--   nvim -l tests/reverseGravityGone_test.lua
local anything = {} -- stands in for everything of the game this test doesn't look at
setmetatable(anything, {
	__index = function() return anything end, __newindex = function() end, __call = function() return anything end,
	__add = function() return anything end, __sub = function() return anything end, __mul = function() return anything end,
	__unm = function() return anything end, __concat = function() return "" end,
})

local MINE, OTHER = 1, 2
local gravity, cars, owned = {}, {}, {}
local function spawn(id)
	cars[id] = {queueLuaCommand = function(_, command) gravity[id] = tonumber(command:match("^obj:setGravity%((.-)%)$")) or gravity[id] end}
	owned[id] = id == MINE or nil
end
local function delete(id) cars[id], owned[id] = nil, nil end -- BeamMP forgets whose car it was as well
getObjectByID = function(id) return cars[id] end
be = setmetatable({getObjectByID = function(_, id) return cars[id] end}, {__index = function() return function() end end})
MPVehicleGE = setmetatable({
	isOwn = function(id) return owned[id] == true end, getOwnMap = function() return {} end,
}, {__index = function() return anything end})
MPConfig = {getNickname = function() return "Me" end}
local camera
core_camera = setmetatable({
	getActiveCamName = function() return camera end,
	setByName = function(_, name) assert(type(name) == "string" and name ~= "", "switches to a real camera") camera = name end,
}, {__index = function() return function() end end})
jsonDecode = function(data) return data end
jsonEncode = function() return "" end
writeFile = function() return true end
dump = function() return "" end
extensions = setmetatable({getLoadedExtensionsNames = function() return {} end}, {__index = function() return anything end})
package.loaded.socket = {gettime = function() return 1000 end}
local upsideDown = {}
SumoUpsideDown = {
	enter = function(id) upsideDown[id] = true end, leave = function(id) upsideDown[id] = nil end,
	clear = function() upsideDown = {} end, onReset = function() end, reset = function() end,
}
setmetatable(_G, {__index = function(_, name)
	if name == "MPGameNetwork" or name == "TriggerServerEvent" or name == "editor" or name == "HeliCam" then return nil end
	return anything
end})
local realPrint = print
print = function() end
local S = dofile("Client/lua/ge/extensions/Sumo.lua")
local function trigger(event, id) S.onReverseGravityTrigger({event = event, subjectID = id, triggerID = 100, triggerName = "gravityTrigger"}) end
local function start(name)
	camera = name
	spawn(MINE)
	spawn(OTHER)
end
local function clean(id, what)
	assert(not upsideDown[id], what .. ": resets normally again")
	assert(sumoHeli.upSign(id) == 1, what .. ": not upside down any more")
end

-- a car that stays
start("orbit")
trigger("enter", MINE)
assert(gravity[MINE] == 9.81 and camera == "chase" and upsideDown[MINE] and sumoHeli.upSign(MINE) == -1, "in the zone")
trigger("exit", MINE)
assert(gravity[MINE] == -9.81 and camera == "orbit", "and out of it")
clean(MINE, "left")
trigger("exit", MINE)
assert(camera == "orbit", "a second exit changes nothing")

-- someone else's car, the crash of clone1
trigger("enter", OTHER)
assert(camera == "orbit" and sumoHeli.upSign(OTHER) == -1, "another car doesn't touch my camera")
delete(OTHER)
trigger("tick", OTHER)
trigger("exit", OTHER)
clean(OTHER, "their car is gone")

-- a car that is gone before its enter arrives
trigger("enter", OTHER)
clean(OTHER, "never really entered")

-- my own car, when the game tells that it is gone and when only the zone does
for _, told in ipairs({true, false}) do
	start("orbit")
	trigger("enter", MINE)
	delete(MINE)
	if told then
		S.onVehicleDestroyed(MINE)
		assert(camera == "orbit", "the camera is put back right away")
		clean(MINE, "destroyed")
	end
	trigger("exit", MINE)
	assert(camera == "orbit", "the camera is put back")
	clean(MINE, "my car is gone")
end

-- another car that disappears leaves my camera alone while I am in the zone
start("orbit")
trigger("enter", MINE)
trigger("enter", OTHER)
delete(OTHER)
S.onVehicleDestroyed(OTHER)
trigger("exit", OTHER)
assert(camera == "chase" and upsideDown[MINE], "still in the zone myself")

-- my car is gone while I am already watching someone else
S.spectatePlayer("a")
assert(camera == "external", "watching")
delete(MINE)
S.onVehicleDestroyed(MINE)
trigger("exit", MINE)
assert(camera == "external", "keeps watching")
S.sumoStopSpectating()
assert(camera == "orbit", "back to my own camera afterwards")

-- the player already used chase, or picked another camera
start("chase")
trigger("enter", MINE)
delete(MINE)
trigger("exit", MINE)
assert(camera == "chase", "keeps the player's own chase camera")
start("orbit")
trigger("enter", MINE)
camera = "driver"
S.onVehicleDestroyed(MINE)
assert(camera == "driver", "keeps the camera the player picked")

-- the arena is removed without an exit
start("orbit")
trigger("enter", MINE)
S.spawnSumoObstacles({arena = "Star", prefab = "{}"})
assert(camera == "orbit", "the camera is put back when the arena is gone")
clean(MINE, "arena gone")
realPrint("reverseGravityGone_test: ok")
