-- The client side of the moving arena parts, with a fake game around it. Run from the repository root with Neovim:
-- nvim -l tests/movers_test.lua
package.path = "Client/lua/common/?.lua;" .. package.path
local now = 100
package.loaded.socket = {gettime = function() return now end}
local vehicles, nextID, packets, pings, camera = {}, 10, {}, 0, 0
local function newVehicle(model, x, y, z)
	nextID = nextID + 1
	local id = nextID
	local veh = {told = {}, model = model}
	function veh:getID() return id end
	function veh:getJBeamFilename() return model end
	function veh:getPosition() return {x = x, y = y, z = z} end
	function veh:getDirectionVector() return {x = 0, y = 1, z = 0} end
	function veh:queueLuaCommand(code) table.insert(self.told, code) end
	function veh:delete() vehicles[id] = nil SumoMovers.onVehicleDestroyed(id) end
	vehicles[id] = veh
	return id, veh
end
getObjectByID = function(id) return vehicles[id] end
getAllVehicles = function()
	local list = {}
	for _, veh in pairs(vehicles) do table.insert(list, veh) end
	return list
end
vec3 = function(x, y, z) return {x = x, y = y, z = z} end
quat = function(...) return {...} end
serialize = vim.inspect
scenetree = {findObject = function() end} -- no decor until the end
log = function(level, _, text) if level ~= "I" then error(text) end end
commands = {setGameCamera = function() camera = camera + 1 end}
MPGameNetwork = {send = function(data) table.insert(packets, data) end}
TriggerServerEvent = function(name) assert(name == "sumoMoverPing") pings = pings + 1 end
local options
core_vehicles = {spawnNewVehicle = function(model, opt) -- like BeamMP: announces it, leaves the free camera, returns nothing
	options = opt
	local id = newVehicle(model, opt.pos.x, opt.pos.y, opt.pos.z)
	SumoMovers.onVehicleSpawned(id)
	MPGameNetwork.send("Os:0:" .. model)
	MPGameNetwork.send("Zp:position")
	commands.setGameCamera()
end}
SumoMovers = dofile("Client/lua/ge/extensions/SumoMovers.lua")
local parts = {
	{type = "arm", position = {0, 0, 435}, startAngle = -90, speedStart = 0.3, speedEnd = 0.55, speedUpTime = 240},
	{type = "lift", position = {-25, 5, 435}, travel = 4, wait = 3, move = 4, phase = 0},
	{type = "lift", position = {25, -5, 435}, travel = 4, wait = 3, move = 4, phase = 7},
}
local function count(model)
	local n = 0
	for _, veh in pairs(vehicles) do if veh.model == model then n = n + 1 end end
	return n
end
local function find(model) for id, veh in pairs(vehicles) do if veh.model == model then return id, veh end end end
local function wasTold(veh, code) return table.concat(veh.told, "\n"):find(code, 1, true) ~= nil end

local car = newVehicle("covet", 40, 40, 435)
SumoMovers.onVehicleSpawned(car)
assert(not SumoMovers.isPart(car))
SumoMovers.show(nil)
SumoMovers.onUpdate(60)
assert(pings == 0 and count("covet") == 1, "an arena without parts")

SumoMovers.show({parts = parts})
SumoMovers.show({parts = parts})
assert(count("sumo_arm") == 1 and count("sumo_lift") == 2 and count("covet") == 1, "one set, also after two messages")
assert(#packets == 6 and packets[1] == "Zp:position", "only the announcement of our own parts is dropped")
MPGameNetwork.send("Os:0:covet")
assert(packets[7] == "Os:0:covet", "other cars are still announced")
assert(camera == 0, "spectators keep their camera")
commands.setGameCamera()
assert(camera == 1, "and the function works again")
assert(options.pos.z == 439, "the second lift starts at the top")
local armID, arm = find("sumo_arm")
assert(SumoMovers.isPart(armID) and arm.playerUsable == false)

SumoMovers.onUpdate(0.01)
assert(pings == 1, "asks for the time right away")
for _ = 1, 20 do SumoMovers.onUpdate(0.5) end
assert(pings >= 20 and pings <= 21)
local fast = pings
for _ = 1, 20 do SumoMovers.onUpdate(0.5) end
assert(pings == fast + 2, "slower after 10 s")

now = 100.3 -- the quickest answer counts: 300 ms, then 20 ms, then 200 ms
SumoMovers.sumoMoverPong("100.0;500.150")
now = 110.02
SumoMovers.sumoMoverPong("110.0;510.110")
now = 120.2
SumoMovers.sumoMoverPong("120.0;520.500")
for _, bad in ipairs({"", "x;y", "5"}) do SumoMovers.sumoMoverPong(bad) end
assert(arm.told[#arm.told - 1]:find("setClock(400.100000)", 1, true), arm.told[#arm.told - 1])
SumoMovers.sumoMoversStart("521.0000")
assert(wasTold(arm, "sumoMover.setStart(521.000000)"))

-- joining halfway: the parts spawn where they are now. Server time 530.3, so 7.5 s after the start
now = 130.2
SumoMovers.show({parts = {parts[2]}, start = 522.8})
assert(math.abs(options.pos.z - 439) < 1e-6, "the first lift is up by now")
SumoMovers.show({parts = parts}) -- the next round
armID, arm = find("sumo_arm")
assert(arm.told[#arm.told]:find("setStart()", 1, true), "stands still again")

-- solid only without a car in it. The tip points to (0, -18)
local function solidWithCarAt(x, y, z)
	arm.told = {}
	local id = newVehicle("covet", x, y, z)
	SumoMovers.wantsSolid(armID, -math.pi / 2)
	vehicles[id] = nil
	return wasTold(arm, "setSolid")
end
assert(not solidWithCarAt(1, -17, 435.5), "at the tip")
assert(not solidWithCarAt(9 * math.cos(-math.pi / 2 + 0.4), 9 * math.sin(-math.pi / 2 + 0.4), 435.5), "halfway, where it bends")
assert(solidWithCarAt(0, 17, 435.5) and solidWithCarAt(8, -15, 435.5) and solidWithCarAt(17, -17, 435.5))
assert(solidWithCarAt(1, -17, 445), "high above it")
SumoMovers.wantsSolid(999, 0)
local liftID, lift = find("sumo_lift")
local at = SumoMovers.partOf(liftID).position
local function liftSolidWithCarAt(x, y, z)
	lift.told = {}
	local id = newVehicle("covet", at[1] + x, at[2] + y, at[3] + z)
	SumoMovers.wantsSolid(liftID, 4, {-4.7, -4.7, -5}, {4.7, 4.7, 0})
	vehicles[id] = nil
	return wasTold(lift, "setSolid")
end
assert(not liftSolidWithCarAt(0, 0, 3) and not liftSolidWithCarAt(5.5, 0, 0), "a car in it")
assert(liftSolidWithCarAt(0, 0, 4.2) and liftSolidWithCarAt(7, 0, 3) and liftSolidWithCarAt(0, 0, -4), "on it, beside it and below it")

-- a reset puts the car upright where it is: on the part under it, else on the fixed floor. x points forward here
local vector = {}
vector.__index = vector
vec3 = function(x, y, z) if type(x) == "table" then x, y, z = x.x, x.y, x.z end return setmetatable({x = x, y = y, z = z}, vector) end
vector.__add = function(a, b) return vec3(a.x + b.x, a.y + b.y, a.z + b.z) end
vector.__sub = function(a, b) return vec3(a.x - b.x, a.y - b.y, a.z - b.z) end
vector.__mul = function(a, k) return vec3(a.x * k, a.y * k, a.z * k) end
function vector:dot(b) return self.x * b.x + self.y * b.y + self.z * b.z end
function vector:normalized() return self * (1 / math.sqrt(self:dot(self))) end
local floor, put, wall -- wall: {x1, x2}, solid between them
castRayStatic = function(from, way, distance)
	if way.z < -0.9 then return floor and floor <= from.z and math.min(distance, from.z - floor) or distance end
	for _, x in ipairs(wall or {}) do
		local d = math.abs(way.x) > 1e-6 and (x - from.x) / way.x or -1
		if d >= 0 and d < distance then distance = d end
	end
	return distance
end
SumoUpsideDown = {
	centerOf = function(veh) return vec3(veh:getPosition()), vec3(1, 2.3, 0.7) end,
	put = function(_, center, forward, up) put = {center = center, forward = forward, up = up} end,
}
local function reset(x, y, z, fixedFloor, isByPlayer)
	local id, veh = newVehicle("covet", x, y, z)
	function veh:getDirectionVector() return vec3(0, 1, 0) end
	function veh:getDirectionVectorUp() return vec3(0, 0, -1) end
	floor, put = fixedFloor, nil
	now = now + 10
	local done = SumoMovers.recover(id, isByPlayer)
	vehicles[id] = nil
	return done
end
local top = 435 + (at[1] < 0 and 0 or 4) -- the two lifts, both stand still
assert(reset(at[1] + 1, at[2], top + 1) and put.center.x == at[1] + 1 and math.abs(put.center.z - top - 0.85) < 1e-6 and put.up.z == 1, "on a lift")
assert(reset(60, 60, 441, 439) and math.abs(put.center.z - 439.85) < 1e-6, "on fixed floor")
assert(not reset(60, 60, 441) and not put, "over nothing: up to the game")
assert(not reset(at[1], at[2], top + 9), "far above the lift")

-- stuck in something: right beside it. Else it stays where it is
local function moved(x, y) return math.sqrt((put.center.x - x) ^ 2 + (put.center.y - y) ^ 2) end
local near = newVehicle("covet", 61, 60, 439.7)
assert(reset(60, 60, 440, 439) and moved(60, 60) > 1 and moved(60, 60) < 4 and math.abs(put.center.z - 439.85) < 1e-6, "out of another car")
assert(math.abs(put.center.x - 61) > 2.3 or math.abs(put.center.y - 60) > 4.9, "all the way out of it")
assert(reset(57, 60, 440, 439) and moved(57, 60) < 1e-6, "close to a car, but not in it")
assert(reset(60, 60, 446, 445) and moved(60, 60) < 1e-6, "high above a car")
vehicles[near] = nil
wall = {60.5, 62.5}
assert(reset(60, 60, 440, 439) and put.center.x < 59.5 + 1e-6 and moved(60, 60) < 4, "out of a wall, on its own side")
assert(reset(58, 60, 440, 439) and moved(58, 60) < 1e-6, "beside a wall")
wall = nil
SumoMovers.show({parts = {{type = "slide", model = "sumo_ram", position = {60, 60, 439}, heading = 0, travel = 0, wait = 1, move = 1, phase = 0}}})
SumoMovers.wantsSolid(find("sumo_ram"), 0, {-1, -1, 0}, {1, 1, 2})
assert(reset(60, 61, 440, 439, true) and moved(60, 61) > 1 and moved(60, 61) < 5, "the player gets out of a moving part")
assert(reset(60, 61, 440, 439) and moved(60, 61) < 1e-6, "the game putting a car there doesn't")
SumoMovers.show({parts = parts})
for id, part in pairs(vehicles) do -- they tell their size again
	if part.model == "sumo_lift" then SumoMovers.wantsSolid(id, 0, {-4.7, -4.7, -5}, {4.7, 4.7, 0}) end
end

-- the game's own reset goes through its spawn.safeTeleport, also outside a round: its ray for the ground misses our parts
local byGame, byReset = 0, 0
spawn = {safeTeleport = function() byGame = byGame + 1 end, safeReset = function() byReset = byReset + 1 end}
quat = function(...) return setmetatable({...}, {__mul = function(a, b) return getmetatable(b) == vector and vec3(0, 1, 0) or a end}) end
SumoMovers.show({parts = {{type = "turntable", model = "sumo_disc", position = {100, 100, 435}, startAngle = 90, speedStart = 0.2, speedEnd = 0.3, speedUpTime = 9,
	deck = true, things = {{0, 0, 3}, {7, 0, 1.8}}}}})
local wrapped = spawn.safeTeleport
SumoMovers.show(SumoMovers.partOf(find("sumo_disc")) and {parts = {SumoMovers.partOf(find("sumo_disc"))}})
assert(spawn.safeTeleport == wrapped, "wrapped once")
SumoMovers.wantsSolid(find("sumo_disc"), math.pi / 2, {-13, -13, -1.2}, {13, 13, 2.9})
local function teleport(x, y, z, toX, toY, toZ, fixedFloor)
	local id, veh = newVehicle("covet", x, y, z)
	function veh:getDirectionVector() return vec3(1, 0, 0) end
	function veh:getDirectionVectorUp() return vec3(0, 0, 1) end
	function veh:getOriginalPosition() return vec3(toX, toY, toZ) end
	function veh:getOriginalRotation() return quat(0, 0, 0, 1) end
	floor, put, byGame, byReset = fixedFloor, nil, 0, 0
	now = now + 10
	spawn.safeTeleport(veh, vec3(toX, toY, toZ), quat(0, 0, 0, 1), nil, nil, nil, nil, true)
	vehicles[id] = nil
	return veh
end
teleport(110, 100, 435.6, 110, 100, 435.6, 426)
assert(byGame == 0 and put.center.x == 110 and math.abs(put.center.z - 435.85) < 1e-6 and put.forward.x == 1, "on the disc, not on the table below it")
teleport(60, 60, 426.5, 110, 100, 435.6, 426)
assert(byGame == 0 and put.center.x == 110 and math.abs(put.center.z - 435.85) < 1e-6 and put.forward.y == 1, "a rewind back onto the disc")
teleport(110, 100, 435.6, 60, 60, 435.6, 435)
assert(byGame == 1 and not put, "to a spawn on fixed floor: the game")
teleport(60, 60, 435.6, 60, 60, 435.6, 435)
assert(byGame == 0 and math.abs(put.center.z - 435.85) < 1e-6, "on the spot on fixed floor, the game would move it away from the parts")
teleport(60, 60, 435.6, 60, 60, 435.6)
assert(byGame == 1 and not put, "over nothing: up to the game")
local home = teleport(110, 100, 435.6, 110, 100, 435.6, 426)
vehicles[home:getID()], put, now = home, nil, now + 10
spawn.safeReset(home)
vehicles[home:getID()] = nil
assert(byReset == 0 and put.center.x == 110 and math.abs(put.center.z - 435.85) < 1e-6, "the reset to where it started")
teleport(100.5, 100, 438.5, 100.5, 100, 438.5, 426)
assert(math.abs(put.center.x - 104.15) < 1e-6 and math.abs(put.forward.y) == 1, "beside the thing in the middle it lay on, not in it")
teleport(100, 107.5, 437, 100, 107.5, 437, 426) -- the disc is turned by 90 degrees
assert(math.abs(put.center.y - 109.95) < 1e-6 and math.abs(put.forward.x) == 1, "beside the other thing")
SumoMovers.show({parts = parts})

SumoMovers.clear()
assert(count("sumo_arm") + count("sumo_lift") == 0 and count("covet") == 1)
spawn.safeTeleport(vehicles[car], vec3(1, 1, 1))
assert(byGame == 1, "without parts everything is up to the game")
local before = pings
SumoMovers.onUpdate(60)
assert(pings == before, "no pings without parts")
newVehicle("sumo_lift", 0, 0, 0) -- left behind by a reloaded extension
SumoMovers.show(nil)
assert(count("sumo_lift") == 0)
-- a jaw warns, bites, and only the own car between the teeth is out, once
SumoMovers.clear()
local sounds, out = {}, {}
Engine = {Audio = {playOnce = function(_, file) table.insert(sounds, file) end}}
getCameraPosition = function() return {x = 0, y = 0, z = 440} end
local inJaw, other = newVehicle("covet", 1, 1, 436), newVehicle("covet", 1, 1, 436)
MPVehicleGE = {getOwnMap = function() return {[inJaw] = {}} end}
SumoUpsideDown = {centerOf = function(veh) return veh:getPosition() end}
Sumo = {onSumoTrigger = function(data) assert(data.triggerName == "outOfBoundTrigger" and data.event == "enter") table.insert(out, data.subjectID) end}
SumoMovers.sumoMoverPong(now .. ";" .. now)
SumoMovers.show({start = now, parts = {{type = "snap", model = "sumo_jaw", position = {0, 0, 435}, heading = 0, from = 50, to = 0, windup = 4, wait = 1, warn = 1, out = 0.5, hold = 1,
	back = 1, phase = 0, warnSound = "creak", hitSound = "bite", crush = {from = {-5, -5, 434}, to = {5, 5, 438}}}}})
for i = 1, 220 do
	now = now + 0.01
	SumoMovers.onUpdate(0.01)
end
assert(#out == 0 and #sounds == 2 and sounds[1] == "/art/sound/movers/creak.wav" and sounds[2] == "/art/sound/movers/bite.wav", "warned, not closed yet")
for i = 1, 700 do
	now = now + 0.01
	SumoMovers.onUpdate(0.01)
end
assert(#out == 1 and out[1] == inJaw and other, "crushed once")
-- a jaw with a row of teeth along x: only a car that they come down through. The car is 2 x 4.6 m
local function bittenAt(x, y, dx, dy)
	SumoMovers.clear()
	local id, veh = newVehicle("covet", x, y, 436)
	function veh:getDirectionVector() return {x = dx, y = dy, z = 0} end
	MPVehicleGE = {getOwnMap = function() return {[id] = {}} end}
	SumoUpsideDown = {centerOf = function(v) return v:getPosition(), {x = 1, y = 2.3, z = 0.7} end}
	out = {}
	SumoMovers.show({start = now, parts = {{type = "snap", model = "sumo_jaw", position = {0, 0, 435}, heading = 0, from = 50, to = 0, windup = 4, wait = 1, warn = 1, out = 0.5, hold = 1,
		back = 1, phase = 0, crush = {from = {-6, -4, 434}, to = {6, 4, 438}, row = {{-4, 0}, {0, -0.3}, {4, 0}}}}}})
	for i = 1, 400 do
		now = now + 0.01
		SumoMovers.onUpdate(0.01)
	end
	vehicles[id] = nil
	return #out == 1
end
assert(bittenAt(0, 0, 0, 1) and bittenAt(2, 1.8, 0, 1) and bittenAt(-3, 0.5, 1, 0), "under the teeth")
assert(not bittenAt(0, 2.9, 0, 1) and not bittenAt(0, -3.2, 0, 1), "with its bumper against the closed teeth")
assert(not bittenAt(0, 1.8, 1, 0) and not bittenAt(5.5, 0, 0, 1), "beside them, across or at the still teeth")
SumoUpsideDown = {centerOf = function(veh) return veh:getPosition() end}

-- decor: a TSStatic without collision that is moved every frame, no vehicle. The fake game turns shapes for a quaternion
-- like the real one may: the usual way or the other way round, the extension finds that out
local objects, nextObject, gameConjugates = {}, 1000, false
local function rotate(q, v) -- v turned by the unit quaternion q
	local ux, uy, uz, w = q[1], q[2], q[3], q[4]
	if gameConjugates then ux, uy, uz = -ux, -uy, -uz end
	local cx, cy, cz = uy * v[3] - uz * v[2], uz * v[1] - ux * v[3], ux * v[2] - uy * v[1]
	local dx, dy, dz = uy * cz - uz * cy, uz * cx - ux * cz, ux * cy - uy * cx
	return {x = v[1] + 2 * (w * cx + dx), y = v[2] + 2 * (w * cy + dy), z = v[3] + 2 * (w * cz + dz)}
end
QuatF = function(x, y, z, w)
	return {getMatrix = function()
		local m = {q = {x, y, z, w}}
		function m:setPosition(p) self.p = p end
		function m:getColumn(i) return i == 3 and self.p or rotate(self.q, i == 0 and {1, 0, 0} or i == 1 and {0, 1, 0} or {0, 0, 1}) end
		return m
	end}
end
createObject = function(class)
	assert(class == "TSStatic")
	nextObject = nextObject + 1
	local obj = {fields = {}, id = nextObject}
	function obj:setField(name, _, value) self.fields[name] = value end
	function obj:registerObject(name) self.name = name end
	function obj:getID() return self.id end
	function obj:setTransform(m) self.transform = m end
	function obj:getTransform() return self.transform end
	function obj:delete() objects[self.id] = nil end
	objects[obj.id] = obj
	return obj
end
scenetree = {
	MissionGroup = {addObject = function() end},
	findObjectById = function(id) return objects[id] end,
	findObject = function(name) for _, o in pairs(objects) do if o.name == name then return o end end end,
}
local function decorAt(id) -- where its origin is, and where its y axis points
	local m = objects[id].transform
	return m.p, m:getColumn(1)
end
local path = require("sumoMoverPath")
local function near(a, b, margin) assert(math.abs(a - b) < (margin or 1e-3), a .. " should be " .. b) end
local function wheelArena()
	return {start = now, parts = {
		{type = "roll", decor = true, shape = "/art/w.dae", position = {0, 0, 450}, heading = 0, startAngle = 0, speedStart = 0.5, speedEnd = 0.5, speedUpTime = 1},
		{type = "roll", decor = true, shape = "/art/g.dae", position = {0, 0, 450}, heading = 0, startAngle = 0, speedStart = 0.5, speedEnd = 0.5, speedUpTime = 1,
			offset = {0, 13, 0}, upright = true},
		{type = "lift", position = {-25, 5, 435}, travel = 4, wait = 3, move = 4, phase = 0},
	}}
end
for _, conjugates in ipairs({false, true}) do
	gameConjugates = conjugates
	SumoMovers = dofile("Client/lua/ge/extensions/SumoMovers.lua") -- finds the game's way anew
	SumoMovers.sumoMoverPong(now .. ";" .. now)
	SumoMovers.show(wheelArena())
	assert(count("sumo_lift") == 1 and #SumoMovers.decor() == 2, "decor parts are no vehicles")
	local wheel, gondola = SumoMovers.decor()[1], SumoMovers.decor()[2]
	assert(objects[wheel.id].fields.collisionType == "None" and objects[wheel.id].fields.shapeName == "/art/w.dae" and objects[wheel.id].dynamic)
	for _ = 1, math.floor(math.pi / 0.5 / 0.01 + 0.5) do -- half a turn at 0.5 rad/s
		now = now + 0.01
		SumoMovers.onUpdate(0.01)
	end
	near(wheel.state, math.pi, 0.01)
	local turned = wheel.state
	local p, y = decorAt(wheel.id)
	near(p.z, 450) near(y.y, math.cos(turned)) near(y.z, math.sin(turned)) -- turned around x: y points to about -y
	p, y = decorAt(gondola.id)
	near(p.y, 13 * math.cos(turned)) near(p.z, 450 + 13 * math.sin(turned)) near(y.y, 1) near(y.z, 0) -- over the top, upright
	for _ = 1, 100 do
		now = now + 0.01
		SumoMovers.onUpdate(0.01)
	end
	near(wheel.state, turned + 0.5, 0.01)
end
SumoMovers.clear()
assert(next(objects) == nil and #SumoMovers.decor() == 0, "cleared")

-- joining while the parts move on the idle clock: shown before the server's time is known, they would stand at their
-- start and take ages to catch up, so they are put where they belong as soon as it is known
SumoMovers = dofile("Client/lua/ge/extensions/SumoMovers.lua")
local turning = {type = "turntable", decor = true, shape = "/art/t.dae", position = {0, 0, 0}, startAngle = 0, speedStart = 0.2, speedEnd = 0.2, speedUpTime = 1}
SumoMovers.show({start = 0, parts = {turning, parts[2]}})
assert(SumoMovers.decor()[1].state == 0 and count("sumo_lift") == 1, "at the start, the time is not known yet")
SumoMovers.sumoMoverPong(now .. ";" .. (now + 1000))
assert(count("sumo_lift") == 1 and #SumoMovers.decor() == 1, "shown again, once")
local state = SumoMovers.decor()[1].state
assert(math.abs(path.turn(state, 0.2 * (now + 1000))) < 1e-6, "where it is on the idle clock: " .. state)
local liftID2, lift2 = find("sumo_lift")
assert(wasTold(lift2, "sumoMover.setStart(0.000000)") and wasTold(lift2, "setClock(1000.000000)"), "and the vehicle part knows the time")
SumoMovers.sumoMoverPong((now - 1) .. ";" .. (now + 1000))
assert(find("sumo_lift") == liftID2, "not again for a better answer")
SumoMovers.clear()
local event
TriggerServerEvent, jsonEncode = function(name, data) event = {name, data} end, function(t) return t.arena .. "=" .. t.motion end
SumoMovers.saveMotion("Carousel", "round")
assert(event[1] == "sumoSaveArenaMotion" and event[2] == "Carousel=round", "the arena editor's toggle")
event = nil
SumoMovers.saveMotion("../x", "off")
assert(event == nil)
local left = createObject("TSStatic")
left:registerObject("sumoDecor1") -- left behind by a reloaded extension
SumoMovers.clear()
assert(next(objects) == nil)
print("movers_test: ok")
