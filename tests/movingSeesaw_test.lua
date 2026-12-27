-- Checks the arena Seesaw. Run from the repository root with Neovim: nvim -l tests/movingSeesaw_test.lua
-- SUMO_DATA: folder with another arenas.json, for when the arena isn't in the one of the repository yet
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
local folder = "Server/Sumo/Data/arenas/Seesaw/"
local arena = assert(vim.json.decode(read((os.getenv("SUMO_DATA") or "Server/Sumo/Data") .. "/arenas.json")).Seesaw, "missing from arenas.json")
local parts = assert(SumoMovers.check(vim.json.decode(read(folder .. "moving.json"))))
assert(#parts == 5 and #arena.goals == 8 and #arena.spawnLocations == 16)

-- the fixed things, as boxes seen from the middle. A platform's legs are below its floor, so it counts as a solid column
local objects, floors, solid, lights = {}, {}, {}, 0
for line in read(folder .. "obstacles.prefab.json"):gmatch("[^\n]+") do
	local object = vim.json.decode(line)
	table.insert(objects, object)
	if object.class == "PointLight" then lights = lights + 1 end
	if object.shapeName then
		io.close(assert(io.open("Client" .. object.shapeName), object.shapeName))
		local x, y, z, s = object.position[1] - X, object.position[2] - Y, object.position[3] - FLOOR, object.scale
		if object.shapeName:find("ind_platform_10x10", 1, true) then
			assert(math.abs(z + 0.0738) < 1e-3, "all floors are level")
			table.insert(floors, {x - 5.006, x + 4.947, y - 4.976, y + 4.976, -22, 0})
			table.insert(solid, floors[#floors])
		else
			assert(object.shapeName:find("buildingblock_concrete", 1, true))
			table.insert(solid, {x - 2 * s[1], x + 2 * s[1], y - s[2] / 2, y + s[2] / 2, z, z + 2 * s[3]})
		end
	end
end
assert(#floors == 28 and lights >= 10 and lights <= 18)
for _, b in ipairs(solid) do
	assert(X + b[1] > -246 and X + b[2] < 30 and Y + b[3] > 78 and Y + b[4] < 400 and FLOOR + b[5] > 400, "outside the hall")
end
local function onFloor(x, y)
	for _, f in ipairs(floors) do
		if x >= f[1] - 0.03 and x <= f[2] + 0.03 and y >= f[3] - 0.03 and y <= f[4] + 0.03 then return true end
	end
	return false
end

local boxes = SumoReferee.bounds(objects, arena.goals)
local function out(x, y, z) return SumoReferee.isOutOfBounds(boxes, {x = X + x, y = Y + y, z = FLOOR + z}) end
assert(not out(0, 0, -1.5) and not out(-60, 10, 0.5) and not out(0, 8, -9) and not out(20, 0, 30), "still in")
assert(out(0, 8, -11) and out(37, 10, -11) and out(120, -140, -40) and out(0, 0, -300), "fell off")

for i, goal in ipairs(arena.goals) do
	local x, y = goal.x - X, goal.y - Y
	assert(math.abs(goal.z - FLOOR - 0.15) < 0.01 and onFloor(x, y), "goal " .. i)
	assert(onFloor(x - 6.6, y) and onFloor(x + 6.6, y) and onFloor(x, y - 6.6) and onFloor(x, y + 6.6), "the zone of goal " .. i .. " sticks out")
end

-- The props: points all over their surface, at most 0.6 m apart
local surfaces = {}
local function surface(model)
	if surfaces[model] then return surfaces[model] end
	local base = "Client/vehicles/" .. model .. "/"
	for _, name in ipairs({model .. ".dae", "base.pc", "info.json", "main.materials.json"}) do read(base .. name) end
	local jbeam, nodes, count = vim.json.decode(read(base .. model .. ".jbeam"))[model], {}, 0
	for i, n in ipairs(jbeam.nodes) do
		if i > 1 and #n == 4 and n[1]:find("^[tb]%d*_?%d*$") then nodes[n[1]], count = {n[2], n[3], n[4]}, count + 1 end
	end
	assert(count <= 60, model .. " has too many nodes")
	local points, edges, volume = {}, {}, 0
	for i, t in ipairs(jbeam.triangles) do
		if i > 1 and #t == 3 then
			local a, b, c = nodes[t[1]], nodes[t[2]], nodes[t[3]]
			for k = 1, 3 do
				local from, to = t[k], t[k % 3 + 1]
				assert(not edges[from .. " " .. to], "two triangles face opposite ways")
				edges[from .. " " .. to] = {from, to}
				local p, q = nodes[from], nodes[to]
				local length = math.sqrt((p[1] - q[1]) ^ 2 + (p[2] - q[2]) ^ 2)
				if p[3] == 0 and q[3] == 0 and (p[1] == q[1] or p[2] == q[2]) then assert(length < 2.5, "nodes too far apart") end
			end
			volume = volume + (a[1] * (b[2] * c[3] - b[3] * c[2]) - a[2] * (b[1] * c[3] - b[3] * c[1]) + a[3] * (b[1] * c[2] - b[2] * c[1])) / 6
			for u = 0, 8 do
				for w = 0, 8 - u do
					local p = {}
					for k = 1, 3 do p[k] = a[k] + (b[k] - a[k]) * u / 8 + (c[k] - a[k]) * w / 8 end
					table.insert(points, p)
				end
			end
		end
	end
	for _, e in pairs(edges) do assert(edges[e[2] .. " " .. e[1]], model .. " isn't closed at " .. e[1] .. " " .. e[2]) end
	assert(volume > 300, model .. " is inside out")
	surfaces[model] = points
	return points
end

-- Where a point of a part is, the same turning as in Client/lua/vehicle/extensions/sumoMover.lua
local function place(part, p, state)
	local c, s, k, l = math.cos(math.rad(part.heading)), math.sin(math.rad(part.heading)), math.cos(state), math.sin(state)
	local y, z = p[2] * k - p[3] * l, p[2] * l + p[3] * k
	return part.position[1] - X + p[1] * c - y * s, part.position[2] - Y + p[1] * s + y * c, part.position[3] - FLOOR + z
end

local closest, reach = math.huge, {}
for i, part in ipairs(parts) do
	assert(part.type == "swing" and part.position[3] == FLOOR)
	assert(math.abs(select(2, path.at(part, 0))) < 1e-6, "starts with a jerk")
	local r = {math.huge, -math.huge, math.huge, -math.huge}
	local points, fastest = surface(part.model), 0
	for step = 0, 40 do
		local state, speed = path.at(part, part.period * step / 40)
		for _, p in ipairs(points) do
			local x, y, z = place(part, p, state)
			r[1], r[2], r[3], r[4] = math.min(r[1], x), math.max(r[2], x), math.min(r[3], y), math.max(r[4], y)
			if p[3] == 0 then fastest = math.max(fastest, math.abs(p[2] * speed)) end
			for _, b in ipairs(solid) do
				local dx, dy, dz = math.max(b[1] - x, x - b[2], 0), math.max(b[3] - y, y - b[4], 0), math.max(b[5] - z, z - b[6], 0)
				closest = math.min(closest, dx * dx + dy * dy + dz * dz)
			end
		end
	end
	assert(fastest <= 1.6 and fastest * 2 * math.pi / part.period <= 2.5, "too wild for cars")
	for j = 1, i - 1 do -- the areas they ever cover
		local o = reach[j]
		assert(math.max(o[1] - r[2], r[1] - o[2], o[3] - r[4], r[3] - o[4]) > 5, "two parts too close together")
	end
	reach[i] = r
end
closest = math.sqrt(closest)
assert(closest >= 0.3, "a part comes within " .. closest .. " m of something fixed")

for i, spawn in ipairs(arena.spawnLocations) do
	local x, y = spawn.x - X, spawn.y - Y
	assert(math.abs(spawn.z - FLOOR - 0.35) < 0.01)
	for _, dx in ipairs({-2.5, 2.5}) do
		for _, dy in ipairs({-1.2, 1.2}) do assert(onFloor(x + dx, y + dy), "spawn " .. i .. " sticks out") end
	end
	for _, r in ipairs(reach) do
		assert(math.max(r[1] - x, x - r[2], r[3] - y, y - r[4]) > 4.5, "a part reaches spawn " .. i)
	end
	for j = 1, i - 1 do
		local other = arena.spawnLocations[j]
		assert(math.sqrt((spawn.x - other.x) ^ 2 + (spawn.y - other.y) ^ 2) >= 5, "spawns too close together")
	end
end

-- No car gets under a floor from the low side of a deck: a wall below every edge that a deck ends at, as wide as the deck
-- and lower than it ever comes
for _, part in ipairs(parts) do
	local long = part.heading == 0
	for _, side in ipairs({-1, 1}) do
		local px, py, half = part.position[1] - X, part.position[2] - Y, long and 4.8 or 6
		local edge, found = px + side * (long and 10 or 7.5), false
		for _, b in ipairs(solid) do
			local face = side > 0 and b[1] or b[2]
			if b[6] < -0.01 and b[6] > -0.1 and b[5] <= -3 and math.abs(face - edge) < 0.12 and b[3] <= py - half and b[4] >= py + half then found = true end
		end
		assert(found, "no wall next to a deck")
	end
end

-- Driving from the far side of one island to the other, straight over the decks, starting at any moment. 7 m/s on average, 5 on a seesaw.
-- Drives on and off a seesaw when the deck is at most 0.12 m above or 0.45 m below the floor (going on, the other way round
-- going off), and on and off a roller when the wheels, 0.8 m from the axis, meet a step of at most 0.15 m.
local function wait(t, free)
	while not free(t) do t = t + 0.05 end
	return t
end
local function over(part, t, from) -- from: -1 is driving to the east
	local step = function(at, side) -- how much higher than the floor the deck is at its end on that side
		local p = {0, -side * 7.15, 0}
		return select(3, place(part, p, (path.at(part, at))))
	end
	if part.heading == 90 then
		t = wait(t, function(at) local h = step(at, from) return h <= 0.12 and h >= -0.45 end)
		return wait(t + 15 / 5, function(at) local h = step(at, -from) return h >= -0.12 and h <= 0.45 end)
	end
	local flat = function(at) return 0.8 * math.sin(math.abs((path.at(part, at)))) <= 0.15 end
	return wait(wait(t, flat) + 20 / 7, flat)
end
local worst, worstSeesaw, worstRoller = 0, 0, 0
for start = 0, 440, 0.25 do -- all periods fit in 440 s
	for _, from in ipairs({-1, 1}) do
		local first, last = parts[from < 0 and 4 or 5], parts[from < 0 and 5 or 4]
		for middle = 1, 3 do
			local side = parts[middle].position[2] - Y
			local bank = function(part) return math.sqrt(20 ^ 2 + (side - (part.position[2] - Y)) ^ 2) / 7 end
			local t = over(first, start + 2 + 19 / 7, from) -- 2 s to turn around and get going
			worstSeesaw = math.max(worstSeesaw, t - start - 2 - 19 / 7)
			t = t + bank(first)
			local before = t
			t = over(parts[middle], t, from)
			worstRoller = math.max(worstRoller, t - before)
			t = over(last, t + bank(last), from) + 4 / 7 -- the zone begins 3.4 m from the edge
			if middle == 2 then worst = math.max(worst, t - start) end
		end
	end
end
assert(worst < arena.safezoneTime - 5, "too far: " .. worst)
print(string.format("movingSeesaw_test: ok. Closest to something fixed %.2f m. Island to island at most %.1f of %d s, a seesaw at most %.1f s, a roller %.1f s",
	closest, worst, arena.safezoneTime, worstSeesaw, worstRoller))
