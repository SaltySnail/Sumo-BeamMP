-- Tests that the spectator helicopter stays below a car that is upside down in a reverse gravity zone.
-- Run from the repository root with LuaJIT (what BeamNG uses), for example the one inside Neovim:
--   nvim -l tests/heliUpsideDown_test.lua

-- Stands in for every game API the test doesn't care about: any field, call or sum gives another stub.
local stub
stub = setmetatable({}, {
	__index = function() return stub end,
	__newindex = function() end,
	__call = function() return stub end,
	__add = function() return stub end,
})
local now = 100
package.loaded["socket"] = { gettime = function() return now end }
for _, name in ipairs({ "extensions", "core_gamestate", "guihooks", "scenetree", "be", "spawn", "settings",
	"core_input_actionFilter", "core_environment", "Engine", "core_vehicles", "core_quickAccess", "simTimeAuthority", "setSpawnpoint",
	"vec3", "quat", "ColorF", "ColorI" }) do
	_G[name] = stub
end
local realPrint = print
print = function() end
local Sumo = dofile("Client/lua/ge/extensions/Sumo.lua")
function removeSumoPrefabs() end -- not under test, needs a loaded level

function vec3(x, y, z) return { x = x, y = y, z = z } end
local altitude, jumpedTo, floorDistance
core_camera = {
	getActiveCamName = function() return "orbit" end,
	setByName = function() end,
	resetCamera = function() end,
	getPosition = function() return vec3(110, 100, 70) end,
}
HeliCam = {
	setAllInOne = function(_, _, height) altitude = height end,
	setAltitude = function(height) altitude = height end,
	teleport = function(pos) jumpedTo = pos end,
	despawnHeli = function() end,
	toggleUiRender = function() end,
}
MPConfig = { getNickname = function() return "me" end }
MPVehicleGE = {
	getPlayerByName = function(name) return { vehicles = { { gameVehicleID = name == "a" and 1 or 2 } } } end,
	getOwnMap = function() return {} end,
	isOwn = function() return false end,
	focusCameraOnPlayer = function() end,
}
function getObjectByID()
	return { getPosition = function() return vec3(100, 100, 50) end, queueLuaCommand = function() end }
end
function castRayStatic(_, _, distance) return math.min(floorDistance, distance) end

local function trigger(id, event)
	jumpedTo = nil
	now = now + 10
	Sumo.onReverseGravityTrigger({ event = event, subjectID = id })
end

floorDistance = 1000
Sumo.spectatePlayer("a")
assert(altitude == 25 and not jumpedTo, "starts above a normal car")

trigger(2, "enter")
assert(altitude == 25 and not jumpedTo, "another car going upside down changes nothing")

trigger(1, "enter")
assert(altitude == -25, "goes below the car")
assert(jumpedTo.x == 125 and jumpedTo.y == 100 and jumpedTo.z == 50, "jumps, on the side the camera was on")

floorDistance = 12
trigger(1, "tick")
assert(altitude == -10 and not jumpedTo, "stays above a floor under the car, without jumping again")

trigger(1, "exit")
assert(altitude == 25 and jumpedTo, "goes back above the car")

-- bouncing on the edge of the zone
floorDistance = 1000
trigger(1, "enter")
now, jumpedTo = now + 0.5, nil
Sumo.onReverseGravityTrigger({ event = "exit", subjectID = 1 })
assert(altitude == 25 and not jumpedTo, "a quick flip back doesn't jump the picture again")

-- switching to a car that is already upside down
Sumo.spectatePlayer("b")
assert(altitude == -25, "starts below a car that is already upside down")

Sumo.sumoStopSpectating()
assert(altitude == 25, "a helicopter the player spawns later isn't left upside down")

-- the zones disappear with the arena
Sumo.onSumoGameEnd("nil")
Sumo.spectatePlayer("b")
assert(altitude == 25, "the next round starts with every car the right way up")

realPrint("heliUpsideDown tests passed")
