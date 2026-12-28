-- Checks the files of every arena with moving parts. What it is like to drive there is checked by tools/moving/check.py.
-- Run from the repository root with Neovim: nvim -l tests/movingArenas_test.lua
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
local function exists(name)
	local file = io.open(name, "rb")
	if file then file:close() end
	return file ~= nil
end
local function checkMaterials(file, where)
	for name, material in pairs(vim.json.decode(read(file))) do
		assert(material.mapTo == name, where .. ": " .. name)
		for key, value in pairs(material.Stages[1]) do
			if key:match("Map$") then assert(exists("Client" .. value), where .. ": no texture " .. value) end
		end
	end
end

local levels = {}
for name, kind in vim.fs.dir("Client/levels") do if kind == "directory" then table.insert(levels, name) end end
local arenas, count = vim.json.decode(read("Server/Sumo/Data/arenas.json")), 0
assert(not arenas.KitDemo, "the demo is not for players")
for name, arena in pairs(arenas) do
	local folder = "Server/Sumo/Data/arenas/" .. name .. "/"
	if exists(folder .. "moving.json") then
		count = count + 1
		local parts = assert(SumoMovers.check(vim.json.decode(read(folder .. "moving.json"))), name)
		assert(#arena.goals >= 8 and #arena.spawnLocations >= 12 and arena.safezoneTime >= 25 and arena.safezoneTime <= 60, name)
		assert(exists(folder .. "picture.jpg"), name .. " has no picture")
		for i, part in ipairs(parts) do
			if part.decor then -- a shape of the arena itself, its materials are those of the level folder below
				assert(exists("Client" .. part.shape), name .. ": " .. part.shape)
			else
				local model = part.model or "sumo_" .. part.type
				local files = "Client/vehicles/" .. model .. "/"
				for _, file in ipairs({model .. ".dae", model .. ".jbeam", "base.pc", "info.json"}) do assert(exists(files .. file), name .. ": " .. files .. file) end
				checkMaterials(files .. "main.materials.json", model)
			end
			for _, sound in ipairs({part.warnSound or "bite", part.hitSound or "bite"}) do assert(exists("Client/art/sound/movers/" .. sound .. ".wav"), name .. ": sound " .. sound) end
			if part.out then assert(part.warn >= 0.6 and part.warnSound, name .. ": part " .. i .. " strikes without a warning") end
			local last = path.at(part, 0)
			for t = 0.01, 60, 0.01 do -- never faster than a car can take
				local state = path.at(part, t)
				local limit = (part.type == "punch" or part.type == "slide" or part.type == "lift") and 16 or 8 -- m/s, or rad/s
				assert(math.abs(state - last) < limit * 0.01, name .. ": part " .. i .. " is too fast")
				last = state
			end
		end
		local objects, own = {}, false
		for line in read(folder .. "obstacles.prefab.json"):gmatch("[^\n]+") do
			local object = vim.json.decode(line)
			table.insert(objects, object)
			if object.shapeName then
				assert(exists("Client" .. object.shapeName), name .. ": " .. object.shapeName)
				own = own or object.shapeName:find("MovingPackAssets/" .. name .. "_", 1, true) ~= nil
			end
		end
		if own then -- made with tools/moving/kit.py
			local first
			for _, level in ipairs(levels) do
				local file = "Client/levels/" .. level .. "/main/MissionGroup/moving_" .. name .. "/main.materials.json"
				first = first or read(file)
				assert(read(file) == first, file .. " differs from the other levels")
			end
			checkMaterials("Client/levels/sumo_dojo/main/MissionGroup/moving_" .. name .. "/main.materials.json", name)
		end
		local boxes = SumoReferee.bounds(objects, arena.goals)
		for _, list in ipairs({arena.goals, arena.spawnLocations}) do
			for _, p in ipairs(list) do
				assert(not SumoReferee.isOutOfBounds(boxes, p), name .. ": out of bounds")
				assert(SumoReferee.isOutOfBounds(boxes, {x = p.x, y = p.y, z = p.z - 45}), name .. ": falling is not out")
			end
		end
	end
end
assert(count >= 8)
print("movingArenas_test: ok, " .. count .. " arenas")
