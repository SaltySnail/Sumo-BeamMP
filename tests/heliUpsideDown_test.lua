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
	"vec3", "quat", "ColorF", "ColorI", "SumoUpsideDown" }) do
	_G[name] = stub
end
local realPrint = print
print = function() end
local Sumo = dofile("Client/lua/ge/extensions/Sumo.lua")
function removeSumoPrefabs() end -- not under test, needs a loaded level

function vec3(x, y, z) return { x = x, y = y, z = z } end
local altitude, jumpedTo, velocity, rotSmoother, spawned
be = { getSurfaceHeightBelow = function() return 50 end } -- the car's floor
local carVelocity = vec3(0, 0, 0)
local roof, floor, wall -- distance from the car, wall: blocks every view that isn't straight up or down on the side x > 100
local cam, camName = vec3(110, 100, 70), "orbit"
core_camera = {
	getActiveCamName = function() return camName end,
	setByName = function(_, name) camName = name end,
	resetCamera = function() end,
	getPosition = function() return cam end,
}
HeliCam = {
	setAllInOne = function(_, _, height) altitude, spawned = height, true end,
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
local function frames(seconds) for _ = 1, math.floor(seconds * 10 + 0.5) do now = now + 0.1 sumoHeli.tick(0.1) end end
local function spectate(name) -- and wait until the helicopter takes over
	Sumo.spectatePlayer(name)
	frames(sumoHeli.HANDOVER_TIME + 0.1)
	assert(not sumoHeli.pending, "the helicopter takes over")
end

-- spectating starts with the game's camera on the car, the helicopter takes over from right there
open()
camName = "driver"
Sumo.spectatePlayer("a")
assert(camName == "orbit" and not spawned and not jumpedTo, "shows the car with the game's camera first")
Sumo.sumoStopSpectating()
frames(1)
assert(not spawned and camName == "driver", "stopping before the helicopter came leaves it away")
cam = vec3(160, 100, 70) -- the game's camera still far from the car
Sumo.spectatePlayer("a")
frames(sumoHeli.HANDOVER_TIME + 0.1)
assert(not spawned, "waits for the game's camera to reach the car")
cam = vec3(110, 100, 70)
frames(0.1)
assert(spawned and near(jumpedTo.x, 110) and near(jumpedTo.y, 100) and near(jumpedTo.z, 71), "starts right where the game's camera is")
Sumo.sumoStopSpectating()
cam = vec3(160, 100, 70)
Sumo.spectatePlayer("a")
spawned = false
frames(sumoHeli.HANDOVER_TIME + sumoHeli.HANDOVER_WAIT + 0.2)
assert(spawned, "but not for ever")
Sumo.sumoStopSpectating()
cam, camName, spawned, jumpedTo = vec3(110, 100, 70), "orbit", false, nil

-- open arena
open()
spectate("a")
assert(altitude == 25, "starts above a normal car")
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
spectate("b")
assert(altitude == -25, "starts below a car that is already upside down")
Sumo.sumoStopSpectating()
assert(altitude == 25, "a helicopter the player spawns later isn't left upside down")
assert(rotSmoother == sumoHeli.DEFAULT_ROT_SMOOTHER, "HeliCam's own camera turning is put back")

-- an arena with a roof, like Hourglass
Sumo.onSumoGameEnd("nil") -- the zones disappear with the arena
roof = 16
now = now + 10
spectate("b")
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

-- SpiralTree: watch from outside the spiral, not from above the tree in its middle
function jsonDecode(value) return value end
Sumo.setSumoArenasData({ Spiral = { spawnLocations = { { x = 125, y = 95, z = 50 }, { x = 135, y = 105, z = 50 } } } })
Sumo.setSumoCurrentArena("Spiral") -- its middle is at x 130, so outside is towards -x from the car at x 100
local realCast = castRayStatic
local steepest, inside -- the turn above blocks views steeper than this, the tree every view towards +x
function castRayStatic(_, dir, distance)
	if dir.z == 1 or dir.z == -1 then return distance end
	if (inside and dir.x > 0.01) or dir.z > steepest then return 0 end
	return distance
end
local eye, still = vec3(100, 100, 51), vec3(0, 0, 0)
local function isOutward(angle) return math.cos(angle) < -0.99 end
steepest, inside = 2, false
local angle, radius, height = sumoHeli.findSpot(eye, still, 25, 0)
assert(isOutward(angle) and radius == 25 and height == 25, "prefers the outward side, even with a clear view from the inside")
steepest, inside = 0.6, true
angle, radius, height = sumoHeli.findSpot(eye, still, 25, 0)
assert(isOutward(angle) and radius > 25 and height == 25, "goes further out when the turn above blocks the outward spot")
steepest = 0.5
angle, radius, height = sumoHeli.findSpot(eye, still, 25, 0)
assert(isOutward(angle) and height < 25, "and lower when that is blocked too")
assert(radius > 1, "no straight-above fallback when an outward spot is free")
steepest = -1
angle, radius = sumoHeli.findSpot(eye, still, 25, 0)
assert(radius == 1, "straight above only when nothing else sees the car")

-- easing around the outside: the spot turns a bit at a time, also in an open arena
steepest, inside = 2, false
sumoHeli.angle, sumoHeli.assist, sumoHeli.untilUpdate = 0.5, 0, 0
cam = vec3(100 + 25 * math.cos(0.5), 100 + 25 * math.sin(0.5), 76)
velocity = nil
sumoHeli.tick(1 / 60)
assert(velocity, "flies it in an arena, without a roof")
local turned = sumoHeli.angle - 0.5
assert(turned > 0 and turned <= sumoHeli.TURN_RATE * sumoHeli.UPDATE_INTERVAL + 1e-9, "turns towards the outside a bit at a time")
castRayStatic = realCast
Sumo.setSumoCurrentArena("")
cam = vec3(105, 100, 66)

Sumo.sumoStopSpectating()
velocity = nil
tick()
assert(not velocity, "leaves the helicopter alone after spectating")

realPrint("heliUpsideDown tests passed")
