-- Tests for Client/lua/ge/extensions/SumoUpsideDown.lua: a car that is reset in a reverse gravity zone comes back
-- hanging under the ceiling with its wheels against it, never inside or on top of it.
-- Run from the repository root with LuaJIT (what the game uses), for example with Neovim:
--   nvim -l tests/upsideDownReset_test.lua
local vector = {}
vector.__index = vector
function vec3(x, y, z)
	if type(x) == "table" then x, y, z = x.x, x.y, x.z end
	return setmetatable({x = x or 0, y = y or 0, z = z or 0}, vector)
end
function vector.__add(a, b) return vec3(a.x + b.x, a.y + b.y, a.z + b.z) end
function vector.__sub(a, b) return vec3(a.x - b.x, a.y - b.y, a.z - b.z) end
function vector.__mul(a, b)
	if type(a) == "number" then a, b = b, a end
	return vec3(a.x * b, a.y * b, a.z * b)
end
function vector.__unm(a) return a * -1 end
function vector:dot(b) return self.x * b.x + self.y * b.y + self.z * b.z end
function vector:cross(b) return vec3(self.y * b.z - self.z * b.y, self.z * b.x - self.x * b.z, self.x * b.y - self.y * b.x) end
function vector:length() return math.sqrt(self:dot(self)) end
function vector:normalized() return self * (1 / self:length()) end
function quatFromDir(dir, up) return {x = 0, y = 0, z = 0, w = 1, dir = vec3(dir), up = vec3(up)} end

-- The world: convex solids, each a list of planes {normal, distance}. A ray sees faces from outside, and with
-- twoSided also from inside. The game's meshes could be either.
local solids, twoSided
local function box(x1, y1, z1, x2, y2, z2)
	return {{vec3(1, 0, 0), x2}, {vec3(-1, 0, 0), -x1}, {vec3(0, 1, 0), y2}, {vec3(0, -1, 0), -y1}, {vec3(0, 0, 1), z2}, {vec3(0, 0, -1), -z1}}
end
function castRayStatic(from, dir, distance)
	dir = dir:normalized()
	local nearest = distance
	for _, planes in ipairs(solids) do
		local enter, leave = -math.huge, math.huge
		for _, plane in ipairs(planes) do
			local speed, gap = plane[1]:dot(dir), plane[2] - plane[1]:dot(from)
			if math.abs(speed) < 1e-9 then
				if gap < 0 then enter = math.huge end
			elseif speed < 0 then enter = math.max(enter, gap / speed)
			else leave = math.min(leave, gap / speed) end
		end
		if enter < leave then
			if enter >= 0 then nearest = math.min(nearest, enter)
			elseif twoSided and leave >= 0 then nearest = math.min(nearest, leave) end
		end
	end
	return nearest
end

-- A car of 2 x 4.6 x 1.4 m, its reference node is not in the middle
local HALF, REF = vec3(1, 2.3, 0.7), vec3(0.1, -0.4, -0.3)
local BOX_CENTER = vec3(0, 0.2, 0.75) -- where the jbeam puts the middle of the car
local commands, resets, others
local function newCar(center, forward, up)
	local car = {forward = forward:normalized(), up = up:normalized()}
	local function side() return car.up:cross(car.forward) end -- the car's own x axis, y points backwards
	function car.setCenter(c) car.pos = c + side() * REF.x - car.forward * REF.y + car.up * REF.z end
	function car.center() return car.pos - side() * REF.x + car.forward * REF.y - car.up * REF.z end
	function car.corners()
		local corners = {}
		for _, x in ipairs({-1, 1}) do for _, y in ipairs({-1, 1}) do for _, z in ipairs({-1, 1}) do
			table.insert(corners, car.center() + side() * (x * HALF.x) + car.forward * (y * HALF.y) + car.up * (z * HALF.z))
		end end end
		return corners
	end
	car.setCenter(center)
	car.initialCollidableNodePosBB = {getExtents = function() return HALF * 2 end, getCenter = function() return BOX_CENTER end}
	function car:getRefNodeId() return 0 end
	function car:getInitialNodePosition() return BOX_CENTER + REF end
	function car:getPosition() return vec3(car.pos) end
	function car:getDirectionVector() return vec3(car.forward) end
	function car:getDirectionVectorUp() return vec3(car.up) end
	function car:queueLuaCommand(command) table.insert(commands, command) end
	function car:resetBrokenFlexMesh() car.repaired = true end
	function car:getId() return 1 end
	function car:setPositionRotation(x, y, z)
		resets = resets + 1
		car.pos = vec3(x, y, z)
		car.forward, car.up = -car.rotation.dir, car.rotation.up
	end
	return car
end
local car
local realQuat = quatFromDir
function quatFromDir(dir, up) -- the car gets the rotation that was made last
	local rotation = realQuat(dir, up)
	if car then car.rotation = rotation end
	return rotation
end
getObjectByID = function(id) return id == 1 and car or nil end
getAllVehicles = function()
	local all = {car}
	for _, other in ipairs(others) do table.insert(all, other) end
	return all
end
be = {nodeGrabber = {clearVehicleFixedNodes = function() end}}

local U = dofile("Client/lua/ge/extensions/SumoUpsideDown.lua")
local CEILING, TOP = 459, 462.2 -- MirrorCity: the underside and the top of the upper city's street
local function world(...) solids = {box(-55, -55, CEILING, 55, 55, TOP), box(-55, -55, 431.8, 55, 55, 435), ...} end
local function setup(center, forward, up)
	commands, resets, others = {}, 0, {}
	car = nil
	car = newCar(center, forward, up)
	U.clear()
	U.enter(1)
end
local function inside(planes, point)
	for _, plane in ipairs(planes) do if plane[1]:dot(point) > plane[2] - 0.01 then return false end end
	return true
end
local function check(what, heading)
	assert(resets == 1, what .. ": reset once, not " .. resets .. " times")
	assert(car.repaired, what .. ": repaired")
	assert(car.up.z < -0.7, what .. ": wheels towards the ceiling")
	for _, corner in ipairs(car.corners()) do
		for _, solid in ipairs(solids) do assert(not inside(solid, corner), what .. ": not inside anything") end
		assert(corner.z < CEILING, what .. ": below the ceiling")
		assert(corner.z > CEILING - 6, what .. ": close to the ceiling")
	end
	if heading then assert(car.forward:dot(heading) > 0.95, what .. ": keeps its direction") end
	assert(table.concat(commands, ";"):find("obj:setGravity(9.81)", 1, true), what .. ": keeps the reverse gravity")
end

local north, east, up, down = vec3(0, 1, 0), vec3(1, 0, 0), vec3(0, 0, 1), vec3(0, 0, -1)
for _, sided in ipairs({false, true}) do
	twoSided = sided
	local kind = sided and " (two sided)" or ""
	world()
	setup(vec3(3, 4, CEILING - 0.75), north, down)
	assert(U.reset(1), "handled")
	check("driving normally" .. kind, north)
	assert(CEILING - car.center().z < 1.1, "right against the ceiling" .. kind)
	assert((car.center() - vec3(3, 4, car.center().z)):length() < 0.01, "on the same spot" .. kind)

	setup(vec3(3, 4, CEILING - 0.75), east, up)
	U.reset(1)
	check("on its roof" .. kind, east)
	setup(vec3(3, 4, CEILING - 1.1), vec3(1, 1, 0), vec3(1, -1, 0))
	U.reset(1)
	check("on its side" .. kind, vec3(1, 1, 0):normalized())
	setup(vec3(3, 4, CEILING - 2.4), down, north)
	U.reset(1)
	check("standing on its nose" .. kind)
	setup(vec3(3, 4, CEILING + 0.6), north, down)
	U.reset(1)
	check("sunk into the street" .. kind, north)
	setup(vec3(3, 4, CEILING + 1.8), north, up)
	U.reset(1)
	check("deep inside the street" .. kind, north)
	setup(vec3(3, 4, TOP + 0.75), north, up)
	U.reset(1)
	check("on the wrong side of the street" .. kind, north)
	setup(vec3(55.8, 4, CEILING - 0.75), north, down)
	U.reset(1)
	check("hanging over the edge" .. kind, north)
	assert(car.center().x < 54.5, "back from the edge" .. kind)

	world(box(4, -5, CEILING - 9, 13, 14, CEILING)) -- a tower hanging next to the car
	setup(vec3(3.4, 4, CEILING - 0.75), north, down)
	U.reset(1)
	check("against a tower" .. kind, north)
	assert(car.center().x < 4, "not through the tower" .. kind)

	solids = {{{vec3(0.3, 0, -1):normalized(), -CEILING / vec3(0.3, 0, -1):length()}, {vec3(0, 0, 1), TOP + 20}}} -- a slope
	setup(vec3(0, 4, CEILING - 1), east, down)
	U.reset(1)
	assert(resets == 1 and car.up:dot(vec3(0.3, 0, -1):normalized()) > 0.999, "level with a slope" .. kind)
	for _, corner in ipairs(car.corners()) do assert(not inside(solids[1], corner), "not in the slope" .. kind) end

	world()
	setup(vec3(3, 4, CEILING - 0.75), north, down)
	others = {{getId = function() return 2 end, getPosition = function() return vec3(3.5, 4, CEILING - 0.8) end}}
	U.reset(1)
	check("next to another car" .. kind, north)
	assert((car.center() - others[1]:getPosition()):length() > 2.4, "not inside another car" .. kind)
end

solids = {}
setup(vec3(3, 4, 450), north, up)
U.reset(1)
assert(resets == 1 and car.up.z < -0.99 and math.abs(car.center().z - 450) < 0.01, "nothing around: turned over where it is")

-- asked twice, because the hold is still counting while the reset is on its way
world()
setup(vec3(3, 4, CEILING - 0.75), north, down)
assert(U.reset(1) and U.reset(1), "both are handled")
assert(resets == 1, "but it is reset once")

-- outside zones the game resets the car
setup(vec3(3, 4, 435.75), north, up)
U.leave(1)
assert(not U.reset(1) and resets == 0, "not in a zone")

-- the game itself reset the car, for example when a round puts it on its spawn: turned over once things are quiet
setup(vec3(3, 4, CEILING - 2), north, up)
U.onReset(1)
U.onUpdate(0.1)
U.onReset(1)
U.onUpdate(0.1)
assert(resets == 0, "waits for the last of the game's resets")
U.onUpdate(0.1)
check("reset by the game", north)
U.onReset(1)
U.onUpdate(0.2)
U.onUpdate(0.2)
assert(resets == 1, "its own reset isn't corrected again")

-- the zone can notice the car just after that reset
setup(vec3(3, 4, CEILING - 2), north, up)
U.leave(1)
U.onReset(1)
U.onUpdate(0.05)
U.enter(1)
U.onUpdate(0.2)
check("zone entered after the reset", north)

-- a car that drives or falls into a zone is left alone
setup(vec3(3, 4, CEILING - 2), north, up)
U.onUpdate(5)
assert(resets == 0, "only after a reset")
print("upsideDownReset_test: ok")
