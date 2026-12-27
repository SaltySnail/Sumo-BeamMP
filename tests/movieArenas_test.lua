-- Checks what is special about the movie arenas (docs/superpowers/specs/2026-12-27-movie-arenas-design.md): their gravity, their
-- number of moving parts, that everything strikes with a warning, and that the boulder and what it hits with stay together.
-- Their files are checked by movingArenas_test.lua, driving there by tools/moving/check.py and joins.py.
-- Run from the repository root with Neovim: nvim -l tests/movieArenas_test.lua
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
local arenas = vim.json.decode(read("Server/Sumo/Data/arenas.json"))
local movies = { -- the name players see, and the gravity where it isn't normal
	IcebergAhead = {name = "Iceberg Ahead"}, IdolThief = {name = "Idol Thief"}, BigApe = {name = "Big Ape"},
	CodeRain = {name = "Red or Blue", gravity = -4}, BalloonHouse = {name = "Balloon House", gravity = -5.5}, DinoGate = {name = "Dino Gate"},
}
local function load(name)
	local objects = {}
	for line in read("Server/Sumo/Data/arenas/" .. name .. "/obstacles.prefab.json"):gmatch("[^\n]+") do table.insert(objects, vim.json.decode(line)) end
	return objects, assert(SumoMovers.check(vim.json.decode(read("Server/Sumo/Data/arenas/" .. name .. "/moving.json"))), name)
end

for name in pairs(movies) do -- the arenas are added one by one
	if not arenas[name] then print("movieArenas_test: " .. name .. " is not built yet") movies[name] = nil end
end
for name, movie in pairs(movies) do
	local arena = arenas[name]
	assert(arena.name == movie.name, name .. " is called " .. tostring(arena.name))
	assert(arena.environment and arena.environment.theme, name .. " has no weather and time of day")
	local objects, parts = load(name)
	-- gravity: one zone around everything one drives on, or none
	local zones = {}
	for _, object in ipairs(objects) do
		if (object.luaFunction or ""):find("onSumoGravityTrigger", 1, true) then table.insert(zones, object) end
	end
	assert(#zones == (movie.gravity and 1 or 0), name .. " has " .. #zones .. " gravity zones")
	if movie.gravity then
		local zone = zones[1]
		assert(tonumber(zone.luaFunction:match("onSumoGravityTrigger%(data, ([%-%d%.]+)")) == movie.gravity, name .. " has another gravity")
		for _, list in ipairs({arena.goals, arena.spawnLocations}) do
			for _, p in ipairs(list) do
				for i, axis in ipairs({"x", "y", "z"}) do assert(math.abs(p[axis] - zone.position[i]) < zone.scale[i] / 2 - 5, name .. ": outside of the gravity zone") end
			end
		end
	end
	local solid, decor, kinds = 0, 0, {}
	for i, part in ipairs(parts) do
		if part.decor then
			decor = decor + 1
		else
			solid = solid + 1
			kinds[part.type] = true
			assert(part.model:find("^sumo_film_"), name .. ": " .. part.model .. " would end up in another zip, see tools/assetPacks.json")
			if part.out then assert(part.warn >= 1 and part.warnSound, name .. ": part " .. i .. " warns too short") end
			if movie.gravity and (part.type == "lift" or part.type == "slide" and part.travel < 20) then -- tyres hold a car less
				assert(part.travel / 2 * (math.pi / part.move) ^ 2 < -movie.gravity * 0.3, name .. ": part " .. i .. " starts too fast for this gravity")
			end
		end
	end
	assert(solid >= 3 and solid <= 5 and decor >= 6, name .. ": " .. solid .. " parts, " .. decor .. " decor parts")
	assert(vim.tbl_count(kinds) >= 2, name .. ": more than one kind of danger")
end

-- the boulder is seen as decor and felt as a part, those have to be in the same place at every moment
if not movies.IdolThief then print("movieArenas_test: ok") return end
local _, parts = load("IdolThief")
local seen, felt
for _, part in ipairs(parts) do
	if part.spin then seen = part end
	if part.type == "turntable" and not part.decor then felt = part end
end
assert(seen and felt and math.abs(seen.offset[1] + seen.spin * (seen.position[3] - 435)) < 1.5, "it rolls, it doesn't slip")
for t = 0, 600, 7 do
	assert(math.abs(path.at(seen, t) - path.at(felt, t)) < 1e-6, "the boulder leaves what it hits with behind")
end
print("movieArenas_test: ok")
