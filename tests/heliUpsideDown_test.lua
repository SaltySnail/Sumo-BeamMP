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
local despawned, orbited, aimedAt, autoFov, fov = 0, 0, nil, true, 35
local others = {} -- positions of cars that aren't at the usual spot, by vehicle id
function quatFromDir(dir) return dir end
be = { getSurfaceHeightBelow = function() return 50 end } -- the car's floor
local carVelocity = vec3(0, 0, 0)
local roof, floor, wall -- distance from the car, wall: blocks every view that isn't straight up or down on the side x > 100
local cam, camName = vec3(110, 100, 70), "orbit"
core_camera = {
	getActiveCamName = function() return camName end,
	setByName = function(_, name) camName = name if name == "orbit" then orbited = orbited + 1 end end,
	resetCamera = function() end,
	getPosition = function() return cam end,
	getFovDeg = function() return fov end,
	setFOV = function(_, value) fov = value end,
	setRotation = function(_, dir) aimedAt = dir end,
}
HeliCam = {
	setAllInOne = function(_, _, height) altitude, spawned = height, true end,
	setAltitude = function(height) altitude = height end,
	setRadius = function() end,
	setVelocity = function(value) velocity = value end,
	teleport = function(pos) jumpedTo = pos end,
	setRotSmoother = function(value) rotSmoother = value end,
	setTarget = function() end,
	toggleAutoFov = function(state) autoFov = state end,
	despawnHeli = function() despawned = despawned + 1 end,
	toggleUiRender = function() end,
}
MPConfig = { getNickname = function() return "me" end }
MPVehicleGE = {
	getPlayerByName = function(name) return { vehicles = { { gameVehicleID = ({ a = 1, b = 2, c = 3 })[name] } } } end,
	getOwnMap = function() return {} end,
	isOwn = function() return false end,
	focusCameraOnPlayer = function() end,
}
function getObjectByID(id)
	return {
		getPosition = function() return others[id] or vec3(100, 100, 50) end,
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

-- switching to another car while the helicopter flies: it glides over, without the game's camera or a new helicopter
open()
spectate("a")
camName = "helicam"
local realVec3 = vec3
function vec3(x, y, z) return { x = x, y = y, z = z, normalized = function(self) return self end } end
cam = vec3(100, 75, 76)
others[3] = vec3(160, 100, 50) -- a car 60 m further
others[2] = vec3(160, 100, 50)
fov = sumoHeli.autoFov(cam, vec3(100, 100, 50))
despawned, orbited, spawned, jumpedTo = 0, 0, false, nil
local function fly(seconds) -- the helicopter really moves. Returns the biggest change of speed and zoom in a frame
	local jerk, zoom = 0, 0
	for _ = 1, math.floor(seconds * 60 + 0.5) do
		local was, wasFov = velocity, fov
		now = now + 1 / 60
		sumoHeli.tick(1 / 60)
		cam = vec3(cam.x + velocity.x / 60, cam.y + velocity.y / 60, cam.z + velocity.z / 60)
		if was then jerk = math.max(jerk, math.abs(velocity.x - was.x), math.abs(velocity.y - was.y), math.abs(velocity.z - was.z)) end
		zoom = math.max(zoom, math.abs(fov - wasFov))
	end
	return jerk, zoom
end
velocity = vec3(0, 0, 0)
Sumo.spectatePlayer("c")
assert(sumoHeli.target == 3 and not sumoHeli.pending and sumoHeli.glide, "goes to the other car right away")
assert(camName == "helicam" and orbited == 0 and despawned == 0 and not spawned, "stays a helicopter")
assert(not autoFov, "eases the zoom itself on the way")
local jerk, zoom = fly(sumoHeli.GLIDE_MAX + 0.1)
assert(not sumoHeli.glide and not jumpedTo, "flies there instead of jumping")
local dx, dy, dz = cam.x - 160, cam.y - 100, cam.z - 51
assert(math.sqrt(dx * dx + dy * dy) < 30 and dz > 20 and dz < 30, "ends above the other car")
assert(jerk < 6, "speeds up and slows down gently, not " .. jerk)
assert(zoom < 1, "and zooms smoothly, not " .. zoom)
assert(autoFov and rotSmoother == sumoHeli.ROT_SMOOTHER, "HeliCam's own zoom and the gentle turning are back")

-- switching again halfway
Sumo.spectatePlayer("a")
fly(0.3)
Sumo.spectatePlayer("c")
assert(sumoHeli.glide and sumoHeli.target == 3 and orbited == 0, "turns around when switching again on the way")
Sumo.sumoStopSpectating()
assert(autoFov and not sumoHeli.glide, "stopping on the way puts HeliCam's zoom back")

-- the next car is behind a wall: it still flies there, higher on the way
cam = vec3(100, 75, 60)
spectate("a")
camName, cam = "helicam", vec3(100, 75, 76)
orbited, despawned, jumpedTo, aimedAt = 0, 0, nil, nil
local castWithWall, ceiling = castRayStatic, 1000
function castRayStatic(from, dir, distance) -- the wall is seen from the helicopter only
	if dir.z == 1 then return math.min(ceiling, distance) end
	return math.abs(dir.z) < 1 and from.x == 100 and from.y == 75 and 1 or distance
end
velocity = vec3(0, 0, 0)
Sumo.spectatePlayer("c")
assert(sumoHeli.glide and sumoHeli.glide.lift > 10, "flies over what is in between")
local highest = 0
local jerk = 0
for _ = 1, 330 do jerk = math.max(jerk, (fly(1 / 60))) highest = math.max(highest, cam.z) end
assert(not jumpedTo and orbited == 0 and despawned == 0, "without cutting to a car behind a wall")
assert(highest > 85 and jerk < 8, "gently, not " .. highest .. " " .. jerk)
assert(not sumoHeli.glide and math.abs(cam.x - 160) < 30 and cam.z < 78, "and comes down at the car")
Sumo.sumoStopSpectating()
camName, cam = "orbit", vec3(100, 80, 60)
spectate("a")
camName, cam, ceiling = "helicam", vec3(100, 75, 76), 5
Sumo.spectatePlayer("c")
assert(sumoHeli.glide and sumoHeli.glide.lift <= 3, "not through a roof")
castRayStatic = castWithWall
Sumo.sumoStopSpectating()
camName, cam = "orbit", vec3(100, 80, 60)
spectate("a")
open()
camName, cam, jumpedTo, orbited = "helicam", vec3(100, 75, 76), nil, 0
others[2] = vec3(400, 100, 50)
velocity = vec3(0, 0, 0)
Sumo.spectatePlayer("b")
assert(sumoHeli.glide, "flies to a car on the other side of a big arena too")
fly(sumoHeli.GLIDE_MAX + 0.1)
assert(not jumpedTo and orbited == 0 and math.abs(cam.x - 400) < 35, "all the way")
others[3] = vec3(2000, 100, 50)
Sumo.spectatePlayer("c")
assert(jumpedTo and not sumoHeli.glide and orbited == 0, "cuts only to a car that is nowhere near")
assert(aimedAt and aimedAt.x * (2000 - jumpedTo.x) + aimedAt.y * (100 - jumpedTo.y) > 0 and aimedAt.z < 0, "looking at it straight away")

-- back to the first car while the game's camera still shows it: that starts over
Sumo.sumoStopSpectating()
camName = "driver"
Sumo.spectatePlayer("a")
Sumo.spectatePlayer("c")
assert(sumoHeli.pending == 3 and camName == "orbit", "switching before the helicopter came shows the next car with the game's camera")
Sumo.sumoStopSpectating()
assert(camName == "driver", "and the camera from before spectating comes back")
vec3, others = realVec3, {}
cam, camName, spawned, jumpedTo, velocity = vec3(110, 100, 70), "orbit", false, nil, nil
now = now + 10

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
camName = "helicam"
Sumo.spectatePlayer("b")
assert(not sumoHeli.pending, "without the game's camera")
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

-- the player turns it around the car with the left stick of a controller
now = now + 10
open()
others, carVelocity = {}, vec3(0, 0, 0)
Sumo.setSumoCurrentArena("Spiral") -- where it flies by itself, outside is towards -x
local stick = { right = 0, up = 0 }
SumoGamepad = { stick = stick }
cam, camName, jumpedTo = vec3(85, 100, 60), "orbit", nil
spectate("a")
camName, velocity, jumpedTo = "helicam", vec3(0, 0, 0), nil
fly(5)
local function around() return math.atan2(cam.y - 100, cam.x - 100) end
local function away() return math.sqrt((cam.x - 100) ^ 2 + (cam.y - 100) ^ 2 + (cam.z - 51) ^ 2) end
local function turnedFrom(from) return sumoHeli.wrap(around() - from) end
local start, height, distance = around(), cam.z, away()
assert(math.cos(start) < -0.95 and not sumoHeli.manual, "flies outside by itself")

stick.right = 0.03
fly(0.5)
assert(not sumoHeli.manual, "a stick that doesn't rest exactly in the middle does nothing")

stick.right = 1
local jerk = fly(1)
assert(turnedFrom(start) > 0.35 and turnedFrom(start) < 0.8, "stick right flies to the right, calmly, not " .. turnedFrom(start))
assert(jerk < 12, "without a jerk, not " .. jerk)
assert(math.abs(away() - distance) < 4 and math.abs(cam.z - height) < 3, "as far away and as high")
assert(rotSmoother == sumoHeli.STICK_ROT_SMOOTHER, "the camera keeps up with the turning")
stick.right = 0
fly(1)
local left = around()
fly(8)
assert(math.abs(turnedFrom(left)) < 0.05 and not jumpedTo, "stays where the player left it")
assert(rotSmoother == sumoHeli.ROT_SMOOTHER, "and aims gently again")

stick.right = -1
fly(1)
assert(turnedFrom(left) < -0.35, "stick left flies the other way")
stick.right, stick.up = 0, -1
fly(5)
assert(cam.z - 51 > 2 and cam.z - 51 < 10, "stick down goes lower, but stays above the car")
stick.up = 1
fly(6)
assert(cam.z - 51 > 23 and cam.z - 51 < 26.5, "stick up goes higher, up to its usual height")
stick.up = 0
fly(1)

left, carVelocity = around(), vec3(15, 0, 0) -- along with a driving car
for _ = 1, 180 do
	others[1] = others[1] or vec3(100, 100, 50)
	others[1].x = others[1].x + 15 / 60
	fly(1 / 60)
end
assert(math.abs(sumoHeli.wrap(math.atan2(cam.y - 100, cam.x - others[1].x) - left)) < 0.1, "goes along with the car on the side the player chose")
carVelocity, others[1] = vec3(0, 0, 0), nil
cam = vec3(cam.x - 45, cam.y, cam.z)
fly(1)

-- a wall in between: only when the player isn't steering it finds its own spot again
local freeCast = castRayStatic
function castRayStatic(_, dir, distance) return math.abs(dir.z) ~= 1 and dir.x > -0.2 and 1 or distance end
stick.right = -1
fly(4)
assert(sumoHeli.manual and not jumpedTo, "the player can steer past a wall")
stick.right = 0
if math.cos(around()) < 0 then stick.right = -1 fly(math.pi / sumoHeli.STICK_TURN) stick.right = 0 end
fly(sumoHeli.STICK_BLOCKED + 2.5)
assert(not sumoHeli.manual, "behind a wall it takes over again")
castRayStatic = freeCast
now = now + 10
fly(3)

-- upside down: below the car, and the player can't get it above
trigger(1, "enter")
cam = vec3(75, 100, 26)
fly(1)
stick.right, stick.up = 1, 1
fly(2)
assert(sumoHeli.isFlying() and sumoHeli.manual and cam.z < 49, "stays below a car that is upside down")
stick.right, stick.up = 0, 0
trigger(1, "exit")
assert(not sumoHeli.manual and jumpedTo, "going to the other side of the car starts over")

-- the next car is watched from the same side, as steeply
stick.right = 1
cam = vec3(75, 100, 76)
fly(0.5)
assert(sumoHeli.manual)
stick.right = 0
function vec3(x, y, z) return { x = x, y = y, z = z, normalized = function(self) return self end } end
stick.right, stick.up = 1, -1
fly(1)
stick.right, stick.up = 0, 0
fly(2)
others[2], others[3] = vec3(160, 130, 50), vec3(130, 160, 50)
local function view(x, y)
	local dx, dy = cam.x - x, cam.y - y
	return math.atan2(dy, dx), math.atan2(cam.z - 51, math.sqrt(dx * dx + dy * dy))
end
local side, steep = view(100, 100)
assert(steep < 0.7, "lower than by itself")
jumpedTo = nil
local function sameView(x, y, what)
	local a, t = view(x, y)
	assert(math.abs(sumoHeli.wrap(a - side)) < 0.08 and math.abs(t - steep) < 0.08, what .. ", not " .. a .. " " .. t .. " but " .. side .. " " .. steep)
end
Sumo.spectatePlayer("b")
fly(sumoHeli.GLIDE_MAX + 3)
sameView(160, 130, "keeps the angle at the next car")
Sumo.spectatePlayer("c")
fly(0.5)
Sumo.spectatePlayer("a") -- while it is still on its way
fly(sumoHeli.GLIDE_MAX + 3)
sameView(100, 100, "also when switching on the way")
assert(not jumpedTo, "and flies all the way")

-- unless a wall is in between there
function castRayStatic(from, dir, distance) return math.abs(dir.z) ~= 1 and from.x == 160 and dir.x * math.cos(side) + dir.y * math.sin(side) > 0.3 and 1 or distance end
Sumo.spectatePlayer("b")
assert(sumoHeli.glide and not sumoHeli.manual, "finds its own spot when a wall blocks that one")
fly(sumoHeli.GLIDE_MAX + 3)
assert(math.abs(sumoHeli.wrap(view(160, 130) - side)) > 0.8, "on another side")
castRayStatic = freeCast
others = {}
Sumo.sumoStopSpectating()
stick.right, velocity = 1, nil
frames(0.2)
assert(not velocity and not sumoHeli.manual, "and nothing to steer after spectating")
assert(not sumoHeli.isFlying(), "so the stick is free again")
SumoGamepad = nil

realPrint("heliUpsideDown tests passed")
