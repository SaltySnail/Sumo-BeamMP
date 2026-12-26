-- Checks the Smash pack arenas against the server's referee: nothing you need to reach may count as out of bounds.
-- Run from the repository root with Neovim: nvim -l tests/smashArenas_test.lua
dofile("Server/Sumo/SumoReferee.lua")
local function read(path)
	local file = assert(io.open(path, "rb"))
	local text = file:read("*a")
	file:close()
	return text
end
local arenas = vim.json.decode(read("Server/Sumo/Data/arenas.json"))
local safezoneTimes = {FinalDestination = 30, Battlefield = 45, SkyTemple = 60, StarFountain = 45}
local X, Y, FLOOR = -106.7, 230.6, 435 -- the middle of every arena

for name, safezoneTime in pairs(safezoneTimes) do
	local arena = assert(arenas[name], name .. " is missing from arenas.json")
	assert(arena.safezoneTime == safezoneTime, name .. " has the wrong safezone time")
	assert(#arena.goals >= 8 and #arena.spawnLocations >= 12, name .. " has too few goals or spawns")
	local objects = {}
	for line in read("Server/Sumo/Data/arenas/" .. name .. "/obstacles.prefab.json"):gmatch("[^\n]+") do
		local object = vim.json.decode(line)
		table.insert(objects, object)
		assert(not (object.luaFunction or ""):lower():find("gravity"), name .. " changes gravity")
		if object.shapeName then
			local file = io.open("Client" .. object.shapeName)
			assert(file, name .. " uses a missing model: " .. object.shapeName)
			file:close()
		end
	end
	local boxes = SumoReferee.bounds(objects, arena.goals)
	local function out(x, y, z) return SumoReferee.isOutOfBounds(boxes, {x = X + x, y = Y + y, z = FLOOR + z}) end
	for _, kind in ipairs({"goals", "spawnLocations"}) do
		for i, p in ipairs(arena[kind]) do
			assert(not out(p.x - X, p.y - Y, p.z - FLOOR), name .. " " .. kind .. " " .. i .. " is out of bounds")
		end
	end
	assert(not out(0, 0, 60), name .. ": a car in the air is not out")
	assert(out(0, 0, -18) and out(90, 90, -40) and out(0, 0, -300), name .. ": a car that fell off is out")
	if name == "FinalDestination" then -- flat and empty, that is the point of it
		for _, object in ipairs(objects) do
			assert(not object.shapeName or object.collisionType == "None" or object.shapeName:find("smFinal.dae", 1, true), "there is an obstacle")
		end
		for _, goal in ipairs(arena.goals) do assert(goal.z == arena.goals[1].z, "every goal is at the same height") end
	end
	for i, goal in ipairs(arena.goals) do
		assert(SumoReferee.zoneStatus(SumoReferee.zone(goal, 1), {x = goal.x, y = goal.y, z = goal.z + 0.5}) ~= "outside", name .. " goal " .. i)
	end
end
print("smashArenas_test: ok")
