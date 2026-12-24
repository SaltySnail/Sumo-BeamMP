-- Checks the space pack arenas against the server's referee: nothing you need to reach may count as out of bounds.
-- Run from the repository root with Neovim: nvim -l tests/spaceArenas_test.lua
dofile("Server/Sumo/SumoReferee.lua")
local function read(path)
	local file = assert(io.open(path, "rb"))
	local text = file:read("*a")
	file:close()
	return text
end
local arenas = vim.json.decode(read("Server/Sumo/Data/arenas.json"))
local safezoneTimes = {StarCarrier = 45, ShuttleLaunch = 60, RingStation = 60, Shipyard = 75}
local gravityZones = {StarCarrier = 0, ShuttleLaunch = 0, RingStation = 1, Shipyard = 4}

for name, safezoneTime in pairs(safezoneTimes) do
	local arena = assert(arenas[name], name .. " is missing from arenas.json")
	assert(arena.safezoneTime == safezoneTime, name .. " has the wrong safezone time")
	assert(#arena.goals >= 6 and #arena.spawnLocations >= 10, name .. " has too few goals or spawns")
	local objects, floor, zones, always, night = {}, math.huge, 0, 0, 0
	for line in read("Server/Sumo/Data/arenas/" .. name .. "/obstacles.prefab.json"):gmatch("[^\n]+") do
		local object = vim.json.decode(line)
		table.insert(objects, object)
		if object.shapeName then
			local file = io.open("Client" .. object.shapeName)
			assert(file, name .. " uses a missing model: " .. object.shapeName)
			file:close()
		end
		if object.class == "PointLight" then
			if object.nightLight == "0" then always = always + 1 else night = night + 1 end
		end
		if object.luaFunction and object.luaFunction:find("onSumoGravityTrigger", 1, true) then zones = zones + 1 end
	end
	assert(zones == gravityZones[name], name .. " has " .. zones .. " gravity zones")
	assert(always > 0 and night > 0, name .. " needs lights that always burn and lights for the night")
	assert(always + night <= 60, name .. " has too many lights")
	local boxes = SumoReferee.bounds(objects, arena.goals)
	local function out(x, y, z) return SumoReferee.isOutOfBounds(boxes, {x = x, y = y, z = z}) end
	for _, kind in ipairs({"goals", "spawnLocations"}) do
		for i, p in ipairs(arena[kind]) do
			floor = math.min(floor, p.z)
			assert(not out(p.x, p.y, p.z), name .. " " .. kind .. " " .. i .. " is out of bounds")
		end
	end
	assert(out(-106.7 + 110, 230.6 + 110, floor - 40) and out(-106.7, 230.6, floor - 300), name .. ": a car that fell off is out")
	for i, goal in ipairs(arena.goals) do
		assert(SumoReferee.zoneStatus(SumoReferee.zone(goal, 1), {x = goal.x, y = goal.y, z = goal.z + 0.5}) ~= "outside", name .. " goal " .. i)
	end
end
print("spaceArenas_test: ok")
