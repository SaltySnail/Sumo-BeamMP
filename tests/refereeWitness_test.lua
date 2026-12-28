-- Tests for Client/lua/ge/extensions/SumoWitness.lua with a fake game around it. Needs jsonEncode, so run it with Neovim:
--   nvim -l tests/refereeWitness_test.lua
local sent = {}
local V = {}
V.__index = V
V.__sub = function(a, b) return setmetatable({x = a.x - b.x, y = a.y - b.y, z = a.z - b.z}, V) end
function V:length() return math.sqrt(self.x ^ 2 + self.y ^ 2 + self.z ^ 2) end
vec3 = function(x, y, z)
	if type(x) == "table" then return setmetatable({x = x.x, y = x.y, z = x.z}, V) end
	return setmetatable({x = x, y = y, z = z}, V)
end
jsonEncode = vim.json.encode
log = function() end
TriggerServerEvent = function(event, data) table.insert(sent, {event = event, data = vim.json.decode(data)}) end
local owners = {[1] = "me", [2] = "ghost", [3] = "honest", [4] = "giant"}
MPVehicleGE = {
	getVehicleByGameID = function(id) return {ownerName = owners[id]} end,
	isOwn = function(id) return id == 1 end,
	getOwnMap = function() return {[1] = {}} end,
}
local function car(id, size)
	return {
		getID = function() return id end, getJBeamFilename = function() return "covet" end,
		getSpawnWorldOOBB = function() return {getHalfExtents = function() return vec3(size[1] / 2, size[2] / 2, size[3] / 2) end} end,
	}
end
getAllVehicles = function() return {car(1, {4, 2, 1.4}), car(3, {4, 2, 1.4}), car(4, {6, 3, 2})} end
map = {objects = {}}
local W = dofile("Client/lua/ge/extensions/SumoWitness.lua")

local function reports(kind)
	local list = {}
	for _, s in ipairs(sent) do if s.event == "sumoWitness" and s.data.kind == kind then list[s.data.target] = s.data end end
	return list
end

W.onUpdate(5)
assert(#sent == 0, "nothing outside a round")
W.setSumoWitness("on")

-- sizes of the other cars, not of my own, sent again only when they change
W.onUpdate(2)
local sizes = reports("size")
assert(sizes.honest and sizes.giant and not sizes.me, "other cars")
assert(sizes.giant.size[1] == 6 and sizes.giant.size[3] == 2)
local count = #sent
W.onUpdate(2)
assert(#sent == count, "unchanged sizes aren't sent again")

-- I hit ghost and honest: honest bounces off, ghost keeps going, I bounce off both
map.objects = {
	[1] = {vel = vec3(10, 0, 0), objectCollisions = {[2] = 1, [3] = 1}},
	[2] = {vel = vec3(-15, 0, 0)},
	[3] = {vel = vec3(-5, 0, 0)},
}
W.onUpdate(0.1)
map.objects[1].vel, map.objects[1].objectCollisions = vec3(-6, 0, 0), {}
map.objects[3].vel = vec3(6, 0, 0)
W.onUpdate(0.3)
W.onUpdate(0.3)
local ghosts = reports("ghost")
assert(ghosts.ghost and not ghosts.honest and not ghosts.me, "only the car that didn't feel the hit")

-- a soft touch doesn't count
W.setSumoWitness("on")
sent = {}
map.objects = {[1] = {vel = vec3(2, 0, 0), objectCollisions = {[2] = 1}}, [2] = {vel = vec3(0, 0, 0)}}
W.onUpdate(0.1) W.onUpdate(1)
assert(not reports("ghost").ghost, "slow contact")

-- shoved by the arm of a moving arena: the same crash as above says nothing
SumoMovers = {isPart = function(id) return id == 77 end}
W.setSumoWitness("on")
sent = {}
map.objects = {
	[1] = {vel = vec3(10, 0, 0), objectCollisions = {[2] = 1}},
	[2] = {vel = vec3(-15, 0, 0), objectCollisions = {}},
}
W.onUpdate(0.1)
map.objects[1].vel, map.objects[1].objectCollisions = vec3(-6, 0, 0), {[77] = 1}
W.onUpdate(0.3) W.onUpdate(0.3)
assert(not reports("ghost").ghost, "touched the arm")

W.setSumoWitness("off")
sent = {}
W.onUpdate(5)
assert(#sent == 0, "off after the round")

print("all referee witness tests passed")
