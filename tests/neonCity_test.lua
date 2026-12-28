-- The rules that the arenas of the neon city (tools/moving/neon.py) share, on top of those in movingArenas_test.lua.
-- Run from the repository root with Neovim: nvim -l tests/neonCity_test.lua
local function read(name)
	local file = assert(io.open(name, "rb"), name .. " is missing")
	local text = file:read("*a")
	file:close()
	return text
end
local NEON = {"MechBay", "NightMarket", "HoverStation", "NeonArcade", "NeonRooftops"}
local arenas = vim.json.decode(read("Server/Sumo/Data/arenas.json"))
local names = vim.json.decode(read("tools/arenaNames/names.json"))

for _, name in ipairs(NEON) do
	local arena = assert(arenas[name], name .. " is not in arenas.json")
	assert(arena.name and arena.name == names[name], name .. " has another name in names.json")
	assert(arena.environment and arena.environment.theme == "night", name .. ": neon needs the dark")
	assert(#arena.goals >= 9 and #arena.spawnLocations >= 14, name .. ": goals or spawns")
	local solid, kinds = 0, {}
	for i, part in ipairs(vim.json.decode(read("Server/Sumo/Data/arenas/" .. name .. "/moving.json")).parts) do
		local where = name .. ": part " .. i .. " (" .. (part.model or part.shape or part.type) .. ")"
		if not part.decor then
			solid = solid + 1
			kinds[part.type] = true
			if part.out then
				assert(part.warn >= 0.8 and part.warnSound and part.hitSound, where .. " strikes without a clear warning")
				if part.type == "punch" then
					local top = (part.travel + (part.windup or 0.25)) / 2 * math.pi / part.out
					assert(top <= 14, where .. " strikes at " .. top .. " m/s")
				end
			end
			if part.crush then assert(part.out, where .. " crushes without a beat") end
			if part.type == "lift" then
				local top = part.travel / 2 * math.pi / part.move
				assert(top <= 1.61, where .. " goes up at " .. top .. " m/s")
			elseif part.type == "slide" then -- a parked car has to stay on it
				local push = part.travel / 2 * (math.pi / part.move) ^ 2
				assert(push <= 2.51, where .. " pushes with " .. push .. " m/s2")
			end
		end
	end
	assert(solid >= 3 and solid <= 5, name .. " has " .. solid .. " parts with physics")
	local count = 0
	for _ in pairs(kinds) do count = count + 1 end
	assert(count >= 2, name .. " has only one kind of moving part")
	local shared, own = 0, {}
	for _, material in pairs(vim.json.decode(read("Client/levels/sumo_dojo/main/MissionGroup/moving_" .. name .. "/main.materials.json"))) do
		for key, value in pairs(material.Stages[1]) do
			if key:match("Map$") and value:find("/mv_neon_", 1, true) then shared = shared + 1 elseif key:match("Map$") then own[value] = true end
		end
	end
	assert(shared > 0, name .. " doesn't use the look of the set")
	assert(vim.tbl_count(own) <= 6, name .. " has " .. vim.tbl_count(own) .. " pictures of its own")
end
print("neonCity_test: ok, " .. #NEON .. " arenas")
