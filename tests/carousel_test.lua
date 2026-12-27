-- Checks the arena Carousel. Run from the repository root with Neovim: nvim -l tests/carousel_test.lua
package.path = "Client/lua/common/?.lua;" .. package.path
local path = require("sumoMoverPath")
dofile("Server/Sumo/SumoReferee.lua")
dofile("Server/Sumo/SumoMovers.lua")
local function read(name)
	local file = assert(io.open(name, "rb"), name .. " is missing")
	local text = file:read("*a")
	file:close()
	return text
end
local X, Y, FLOOR = -106.7, 230.6, 435 -- the middle
local folder = "Server/Sumo/Data/arenas/Carousel/"
local arena = assert(vim.json.decode(read("Server/Sumo/Data/arenas.json")).Carousel, "missing from arenas.json")
local parts = assert(SumoMovers.check(vim.json.decode(read(folder .. "moving.json"))))
assert(arena.safezoneTime == 30 and #arena.goals == 8 and #arena.spawnLocations == 12)

local objects, platforms = {}, {}
for line in read(folder .. "obstacles.prefab.json"):gmatch("[^\n]+") do
	local object = vim.json.decode(line)
	table.insert(objects, object)
	if object.shapeName then io.close(assert(io.open("Client" .. object.shapeName), object.shapeName)) end
	if (object.shapeName or ""):find("ind_platform_10x10") then
		table.insert(platforms, {x = object.position[1] - X, y = object.position[2] - Y, z = object.position[3] + 0.0738 - FLOOR})
	end
end
assert(#platforms == 16 + 28 + 2)
local function floorAt(x, y) -- height of the platform there, nil over an opening
	for _, p in ipairs(platforms) do
		if math.abs(x - p.x) <= 5 and math.abs(y - p.y) <= 5 then return p.z end
	end
end

local boxes = SumoReferee.bounds(objects, arena.goals)
local function out(x, y, z) return SumoReferee.isOutOfBounds(boxes, {x = X + x, y = Y + y, z = FLOOR + z}) end
assert(not out(0, 0, 0.5) and not out(-25, 5, 0) and not out(35, 0, 30) and not out(25, 0, -13), "still in")
assert(out(25, 0, -16) and out(80, 0, -30) and out(0, 0, -300), "fell off")

for i, goal in ipairs(arena.goals) do
	local x, y, z = goal.x - X, goal.y - Y, goal.z - FLOOR
	assert(math.abs(z - 0.15 - assert(floorAt(x, y), "goal over an opening")) < 0.01, "goal " .. i .. " isn't on its platform")
	assert(floorAt(x, y) == 0 and math.sqrt(x * x + y * y) < path.ARM_TO or math.abs(floorAt(x, y) - 4) < 0.001)
end
for i, spawn in ipairs(arena.spawnLocations) do
	local x, y = spawn.x - X, spawn.y - Y
	assert(math.abs(spawn.z - 0.35 - FLOOR - floorAt(x, y)) < 0.01, "spawn " .. i)
	assert(math.sqrt(x * x + y * y) > path.ARM_TO + 0.3 + 3, "the arm reaches spawn " .. i)
	for j = 1, i - 1 do
		local other = arena.spawnLocations[j]
		assert(math.sqrt((spawn.x - other.x) ^ 2 + (spawn.y - other.y) ^ 2) >= 4.9, "spawns too close together")
	end
end

assert(#parts == 3 and parts[1].type == "arm" and parts[1].position[1] == X and parts[1].position[2] == Y)
for i = 2, 3 do -- each lift fills an opening between the middle and the ring, and reaches both
	local part = parts[i]
	local x, y, side = part.position[1] - X, part.position[2] - Y, i == 2 and -1 or 1
	assert(part.type == "lift" and not floorAt(x, y) and floorAt(x - 10 * side, y) == 0 and math.abs(floorAt(x + 10 * side, y) - part.travel) < 0.001)
end
for t = 0, 60, 0.5 do assert(math.abs(path.lift(parts[2], t) + path.lift(parts[3], t) - 4) < 1e-6, "one is up when the other is down") end
-- just missed a lift that leaves: back at the bottom within 14 s and up 4 s later, which leaves 12 of the 30 s for driving
assert(2 * (parts[2].wait + parts[2].move) == 14)
print("carousel_test: ok")
