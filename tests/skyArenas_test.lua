-- Checks the Sky pack arenas against the server's referee: nothing you need to reach may count as out of bounds.
-- Run from the repository root with Neovim: nvim -l tests/skyArenas_test.lua
dofile("Server/Sumo/SumoReferee.lua")
local function read(path)
	local file = assert(io.open(path, "rb"))
	local text = file:read("*a")
	file:close()
	return text
end
-- BeamNG reads a number at the end of a mesh's name as the size in pixels from which it is drawn. 0 is never drawn, but still solid
local function checkVisible(shapeName, solid)
	local dae = read("Client" .. shapeName)
	local visible, collision = 0, 0
	for node in dae:gmatch('<node .-</node>') do
		local name, mesh = node:match('name="([^"]+)" type="NODE">%s*<matrix[^>]*>[^<]*</matrix>%s*<instance_geometry url="#([^"]+)"')
		if name and name:match("^Colmesh") then
			collision = collision + 1
		elseif name then
			assert(not name:match("%d$"), shapeName .. " has a mesh that BeamNG hides, its name ends in a number: " .. name)
			local geometry = assert(dae:match('<geometry id="' .. vim.pesc(mesh) .. '".-</geometry>'), shapeName .. " misses the mesh of " .. name)
			assert(geometry:match('<triangles [^>]*count="[1-9]'), shapeName .. " has an empty mesh: " .. name)
			visible = visible + 1
		end
	end
	assert(visible > 0, shapeName .. " has nothing to see")
	assert(not solid or collision > 0, shapeName .. " should be solid but has no collision mesh")
end
local arenas = vim.json.decode(read("Server/Sumo/Data/arenas.json"))
local safezoneTimes = {EventHorizon = 45, RuneCircle = 45, CloudTemple = 60, MoonlitFountain = 45}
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
			checkVisible(object.shapeName, object.collisionType ~= "None")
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
	for i, goal in ipairs(arena.goals) do
		assert(SumoReferee.zoneStatus(SumoReferee.zone(goal, 1), {x = goal.x, y = goal.y, z = goal.z + 0.5}) ~= "outside", name .. " goal " .. i)
	end
end
print("skyArenas_test: ok")
