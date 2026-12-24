-- Tests for the game's part of the admin menu's tests (Client/lua/ge/extensions/SumoTests.lua) with a fake game.
-- Run from the repository root with any Lua 5.1+ interpreter:
--   lua tests/testActions_test.lua
local function equal(actual, expected, what)
	if actual ~= expected then
		error(what .. ": expected " .. tostring(expected) .. ", got " .. tostring(actual), 2)
	end
end

local vec = {}
vec.__index = vec
function vec3(x, y, z) return setmetatable({x = x, y = y, z = z}, vec) end
function vec.__add(a, b) return vec3(a.x + b.x, a.y + b.y, a.z + b.z) end
function vec.__sub(a, b) return vec3(a.x - b.x, a.y - b.y, a.z - b.z) end
function vec.__mul(a, n) return vec3(a.x * n, a.y * n, a.z * n) end
function vec.__div(a, n) return vec3(a.x / n, a.y / n, a.z / n) end
function vec:distance(b) local d = self - b return math.sqrt(d.x ^ 2 + d.y ^ 2 + d.z ^ 2) end
function vec:normalized() return self / self:distance(vec3(0, 0, 0)) end

local world, nextId, replies, camera = {}, 0, {}, nil
local ownCar = {getId = function() return 999 end}
world[999] = ownCar
be = {
	getObjectByID = function(_, id) return world[id] end,
	getPlayerVehicle = function() return ownCar end,
}
local spawnLimit = 100
core_vehicles = {spawnNewVehicle = function(_, options)
	if nextId >= spawnLimit then return false end
	nextId = nextId + 1
	local veh = {id = nextId, pos = options.pos, up = 1}
	function veh:getId() return self.id end
	function veh:getPosition() return self.pos end
	function veh:getDirectionVectorUp() return vec3(0, 0, self.up) end
	function veh:queueLuaCommand() end
	function veh:delete() world[self.id] = nil end
	world[veh.id] = veh
	return veh
end}
spawn = {safeTeleport = function(veh, pos) veh.pos = pos end}
quatFromEuler = function() return {} end
quatFromDir = function() return {x = 0, y = 0, z = 0, w = 1} end
commands = {setFreeCamera = function() camera = "free" end, setGameCamera = function() camera = "game" end}
core_camera = {setPosRot = function() end}
log = function() end
jsonDecode = function(data) return data end
jsonEncode = function(data) return data end
TriggerServerEvent = function(name, data) if name == "sumoTestReply" then table.insert(replies, data) end end

local T = dofile("Client/lua/ge/extensions/SumoTests.lua")
local spawns = {}
for i = 1, 5 do spawns[i] = {x = i * 10, y = 0, z = 100} end

local function run(seconds) for _ = 1, seconds * 10 do T.onUpdate(0.1) end end
local function carsLeft() local n = 0 for id in pairs(world) do if id ~= 999 then n = n + 1 end end return n end

-- finds every kind of problem, and removes only its own cars
T.sumoTestRequest({id = 1, action = "carsOnSpawns", args = {config = {model = "covet"}, spawns = spawns, seconds = 5}})
run(6)
equal(carsLeft(), 5, "a car on every spawn")
equal(#replies, 0, "still waiting")
world[1].pos = vec3(10, 0, 90)
world[2].up = -1
world[3].pos = vec3(30, 6, 100)
world[4] = nil
run(6)
equal(#replies, 1, "answered")
equal(replies[1].id, 1, "the id of the request")
local problems = replies[1].result.problems
equal(#problems, 4, "the car that stayed is fine")
equal(problems[1].problem, "fell 10.0 m", "fell")
equal(problems[2].problem, "flipped over", "flipped")
equal(problems[3].problem, "is 6.0 m away from its spawn", "moved")
assert(problems[4].problem:find("MaxCars"), "removed by the server")
equal(carsLeft(), 0, "test cars are gone")
equal(world[999], ownCar, "the admin's car stays")

-- cars that don't spawn
spawnLimit = nextId + 4
T.sumoTestRequest({id = 2, action = "carsOnSpawns", args = {config = {model = "covet"}, spawns = spawns, seconds = 1}})
run(10)
equal(#replies[2].result.problems, 1, "one car missing")
equal(replies[2].result.problems[1].problem, "didn't spawn", "didn't spawn")
spawnLimit = 1000

-- stopping halfway, errors and unknown actions
T.sumoTestRequest({id = 3, action = "lookAtArena", args = {spawns = spawns}})
run(1)
equal(camera, "free", "looks at the arena")
T.sumoTestRequest({id = 4, action = "carsOnSpawns", args = {config = {model = "covet"}, spawns = spawns, seconds = 5}})
run(3)
T.sumoTestCleanup()
equal(carsLeft(), 0, "stopping removes the cars")
equal(camera, "game", "stopping gives the camera back")
run(20)
equal(#replies, 3, "a stopped action never answers")
T.sumoTestRequest({id = 5, action = "carsOnSpawns", args = {}})
run(1)
assert(replies[4].error, "an error is sent back")
T.sumoTestRequest({id = 6, action = "nope", args = {}})
assert(replies[5].error:find("nope"), "unknown action")

print("all test action tests passed")
