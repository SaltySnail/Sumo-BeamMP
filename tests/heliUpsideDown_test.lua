-- Tests that the spectator helicopter stays below a car that is upside down in a reverse gravity zone,
-- and between the car and the roof (or floor) in arenas that have one.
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
local altitude, jumpedTo, velocity, rotSmoother
local carVelocity = vec3(0, 0, 0)
local roof, floor, wall -- distance from the car, wall: blocks every view that isn't straight up or down on the side x > 100
local cam, camName = vec3(110, 100, 70), "orbit"
core_camera = {
	getActiveCamName = function() return camName end,
	setByName = function() end,
	resetCamera = function() end,
	getPosition = function() return cam end,
}
HeliCam = {
	setAllInOne = function(_, _, height) altitude = height end,
	setAltitude = function(height) altitude = height end,
	setRadius = function() end,
	setVelocity = function(value) velocity = value end,
	teleport = function(pos) jumpedTo = pos end,
	setRotSmoother = function(value) rotSmoother = value end,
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
	return {
		getPosition = function() return vec3(100, 100, 50) end,
		getVelocity = function() return carVelocity end,
		queueLuaCommand = function() end,
	}
end
function castRayStatic(_, dir, distance)
	if dir.z == 1 then return math.min(roof, distance) end
	if dir.z == -1 then return math.min(floor, distance) end
	return wall and dir.x > 0.01 and 1 or distance
end

local function open() roof, floor, wall = 1000, 1000, false end
local function trigger(id, event)
	jumpedTo = nil
	now = now + 10
	Sumo.onReverseGravityTrigger({ event = event, subjectID = id })
end
local function near(value, expected) return math.abs(value - expected) < 0.01 end
local function tick() -- one position check
	now = now + sumoHeli.UPDATE_INTERVAL
	sumoHeli.tick(sumoHeli.UPDATE_INTERVAL)
end

-- open arena
open()
Sumo.spectatePlayer("a")
assert(altitude == 25, "starts above a normal car")
assert(near(jumpedTo.x, 125) and near(jumpedTo.y, 100), "on the side the camera was on")
assert(rotSmoother == sumoHeli.ROT_SMOOTHER, "turns the camera gently while spectating")

trigger(2, "enter")
assert(altitude == 25 and not jumpedTo, "another car going upside down changes nothing")

trigger(1, "enter")
assert(altitude == -25 and jumpedTo, "goes below the car")

floor = 11
trigger(1, "tick")
assert(altitude == -10 and not jumpedTo, "stays above a floor under the car, without jumping again")

open()
trigger(1, "exit")
assert(altitude == 25 and jumpedTo, "goes back above the car")

-- bouncing on the edge of the zone
trigger(1, "enter")
now, jumpedTo = now + 0.5, nil
Sumo.onReverseGravityTrigger({ event = "exit", subjectID = 1 })
assert(altitude == 25 and not jumpedTo, "a quick flip back doesn't jump the picture again")

-- the player changes the height with HeliCam's keys
altitude = 40
tick()
assert(altitude == 40, "the player's own height is kept while nothing changes")

-- switching to a car that is already upside down
now = now + 10
Sumo.spectatePlayer("b")
assert(altitude == -25, "starts below a car that is already upside down")
Sumo.sumoStopSpectating()
assert(altitude == 25, "a helicopter the player spawns later isn't left upside down")
assert(rotSmoother == sumoHeli.DEFAULT_ROT_SMOOTHER, "HeliCam's own camera turning is put back")

-- an arena with a roof, like Hourglass
Sumo.onSumoGameEnd("nil") -- the zones disappear with the arena
roof = 16
now = now + 10
Sumo.spectatePlayer("b")
assert(altitude == 15, "stays under the roof")
camName, cam = "helicam", vec3(105, 100, 66)
velocity = nil
tick()
assert(velocity, "flies along with the car under a roof")

-- a wall in front of the car
now, jumpedTo, wall = now + 10, nil, true
tick()
assert(not jumpedTo, "a short obstruction doesn't make the picture jump")
for _ = 1, 4 do tick() end
assert(not jumpedTo, "glides instead of jumping while the car is out of sight for a moment")
assert(velocity.x < 0, "flies towards the free side")
for _ = 1, 7 do tick() end
assert(jumpedTo and jumpedTo.x <= 100.01, "jumps to the free side as a last resort when the car stays out of sight")

-- a car rocking back and forth
now, jumpedTo, wall = now + 10, nil, false
local function frame() now = now + 1 / 60 sumoHeli.tick(1 / 60) end
carVelocity = vec3(10, 0, 0)
for _ = 1, 120 do frame() end
local before = velocity.x
carVelocity = vec3(-10, 0, 0)
frame()
assert(math.abs(velocity.x - before) < 1, "the helicopter doesn't jerk around when the car reverses")
for _ = 1, 120 do frame() end
assert(velocity.x < -5, "and still follows the car")
assert(not jumpedTo, "without teleporting")
carVelocity = vec3(0, 0, 0)

Sumo.sumoStopSpectating()
velocity = nil
tick()
assert(not velocity, "leaves the helicopter alone after spectating")

realPrint("heliUpsideDown tests passed")
