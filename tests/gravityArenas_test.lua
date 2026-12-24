-- Checks the gravity pack arenas against the server's referee: nothing you need to reach may count as out of bounds.
-- Run from the repository root with Neovim: nvim -l tests/gravityArenas_test.lua
dofile("Server/Sumo/SumoReferee.lua")
local function read(path)
	local file = assert(io.open(path, "rb"))
	local text = file:read("*a")
	file:close()
	return text
end
local arenas = vim.json.decode(read("Server/Sumo/Data/arenas.json"))
local safezoneTimes = {MoonBase = 45, AsteroidBelt = 75, MirrorCity = 60, Hourglass = 30, VolcanoClimb = 90, PirateCove = 75}
local ceilings = {MirrorCity = 24, Hourglass = 18}

for name, safezoneTime in pairs(safezoneTimes) do
	local arena = assert(arenas[name], name .. " is missing from arenas.json")
	assert(arena.safezoneTime == safezoneTime, name .. " has the wrong safezone time")
	local objects, floor = {}, math.huge
	for line in read("Server/Sumo/Data/arenas/" .. name .. "/obstacles.prefab.json"):gmatch("[^\n]+") do
		local object = vim.json.decode(line)
		table.insert(objects, object)
		if object.shapeName then
			local file = io.open("Client" .. object.shapeName)
			assert(file, name .. " uses a missing model: " .. object.shapeName)
			file:close()
		end
	end
	local boxes = SumoReferee.bounds(objects, arena.goals)
	local function out(x, y, z) return SumoReferee.isOutOfBounds(boxes, {x = x, y = y, z = z}) end
	for _, kind in ipairs({"goals", "spawnLocations"}) do
		for i, p in ipairs(arena[kind]) do
			floor = math.min(floor, p.z)
			assert(not out(p.x, p.y, p.z), name .. " " .. kind .. " " .. i .. " is out of bounds")
		end
	end
	local x, y = -106.7, 230.6
	assert(out(x + 90, y + 90, floor - 40) and out(x, y, floor - 300), name .. ": a car that fell off is out")
	for i, goal in ipairs(arena.goals) do -- a car standing in the safezone is safe, also upside down on a ceiling
		local up = ceilings[name] and goal.z > floor + 5 and -0.5 or 0.5
		assert(SumoReferee.zoneStatus(SumoReferee.zone(goal, 1), {x = goal.x, y = goal.y, z = goal.z + up}) ~= "outside", name .. " goal " .. i)
	end
	if ceilings[name] then
		assert(not out(x + 40, y, floor + ceilings[name] + 4), name .. ": the ceiling itself is not out")
		assert(out(x + 80, y, floor + ceilings[name] + 60), name .. ": a car that fell up is out")
	end
	if name == "VolcanoClimb" then
		assert(out(x, y, 415 + 30.6), "a car in the lava is out")
		assert(not out(x + 11, y, 415 + 34.5) and not out(x + 20, y, 415 + 34.5), "a car on the rim is not")
	end
end
print("gravityArenas_test: ok")
