-- Checks the arena Turntables. Run from the repository root with Neovim: nvim -l tests/movingTurntables_test.lua
-- SUMO_DATA: another Data folder to read arenas.json from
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
local DOME = 6.6 -- m, SumoReferee's DOME_RADIUS
local CAR = 2.5 -- m, from the middle of a car to its corners
local folder = "Server/Sumo/Data/arenas/Turntables/"
local arena = assert(vim.json.decode(read((os.getenv("SUMO_DATA") or "Server/Sumo/Data") .. "/arenas.json")).Turntables, "missing from arenas.json")
local parts = assert(SumoMovers.check(vim.json.decode(read(folder .. "moving.json"))))
assert(#parts == 4 and #arena.goals == 9 and #arena.spawnLocations == 16)

local function inHall(x, y, z, what)
	x, y, z = x + X, y + Y, z + FLOOR
	assert(x > -246 and x < 30 and y > 78 and y < 400 and z > 400 and z < 526, what .. " is outside the hall")
end
local function numbers(text)
	local list = {}
	for n in text:gmatch("%S+") do table.insert(list, tonumber(n)) end
	return list
end

-- fixed platforms: the triangles of their collision meshes, as {x, y, z, x, y, z, x, y, z}
local loaded = {}
local function collision(name)
	if loaded[name] then return loaded[name] end
	local mesh = assert(read("Client" .. name):match('<geometry id="Colmesh%-1%-mesh".-</geometry>'), "no collision mesh")
	local p = numbers(mesh:match('id="Colmesh%-1%-p%-a"[^>]*>([^<]*)<'))
	local list = {}
	for indices in mesh:gmatch("<p>([^<]*)</p>") do
		local v = numbers(indices)
		for i = 1, #v, 9 do -- vertex, normal, uv
			local triangle = {}
			for k = 0, 2 do for axis = 1, 3 do table.insert(triangle, p[v[i + 3 * k] * 3 + axis]) end end
			table.insert(list, triangle)
		end
	end
	loaded[name] = list
	return list
end
local objects, tiles, lights = {}, {}, 0
for line in read(folder .. "obstacles.prefab.json"):gmatch("[^\n]+") do
	local object = vim.json.decode(line)
	table.insert(objects, object)
	if object.class == "PointLight" then
		lights = lights + 1
		inHall(object.position[1] - X, object.position[2] - Y, object.position[3] - FLOOR, "a light")
	elseif object.shapeName then
		local m, at = object.rotationMatrix, object.position
		local tile = {x = at[1] - X, y = at[2] - Y, top = {}, all = {}}
		assert(at[3] == FLOOR)
		for _, t in ipairs(collision(object.shapeName)) do
			local world = {}
			for k = 1, 7, 3 do
				world[k], world[k + 1], world[k + 2] = tile.x + t[k] * m[1] + t[k + 1] * m[4], tile.y + t[k] * m[2] + t[k + 1] * m[5], t[k + 2]
				inHall(world[k], world[k + 1], world[k + 2], "a platform")
			end
			table.insert(tile.all, world)
			if t[3] == 0 and t[6] == 0 and t[9] == 0 then
				assert((world[4] - world[1]) * (world[8] - world[2]) - (world[5] - world[2]) * (world[7] - world[1]) > 0, "the floor faces down")
				table.insert(tile.top, world)
			end
		end
		table.insert(tiles, tile)
	end
end
assert(#tiles == 9 and lights >= 10 and lights <= 18)
local function floorAt(x, y) -- the platform there, nil over an opening or a disc
	for _, tile in ipairs(tiles) do
		for _, t in ipairs(tile.top) do
			local inside = true
			for k = 0, 2 do
				local ax, ay, bx, by = t[3 * k + 1], t[3 * k + 2], t[(3 * k + 3) % 9 + 1], t[(3 * k + 3) % 9 + 2]
				if (bx - ax) * (y - ay) - (by - ay) * (x - ax) < -1e-6 then inside = false break end
			end
			if inside then return tile end
		end
	end
end
local function carStands(x, y) -- with all of the car on it, whichever way it looks
	for a = 0, 345, 15 do
		if not floorAt(x + CAR * math.cos(math.rad(a)), y + CAR * math.sin(math.rad(a))) then return false end
	end
	return floorAt(x, y) ~= nil
end

local boxes = SumoReferee.bounds(objects, arena.goals)
local function out(x, y, z) return SumoReferee.isOutOfBounds(boxes, {x = X + x, y = Y + y, z = FLOOR + z}) end
for x = -60, 60, 5 do
	for y = -60, 60, 5 do
		assert(not out(x, y, 0.3) and not out(x, y, -5) and not out(x, y, 20), "still in")
		assert(out(x, y, -10) and out(x, y, -34) and out(x, y, -300), "fell off")
	end
end

-- discs
local discs = {}
for i, part in ipairs(parts) do
	local jbeam = vim.json.decode(read("Client/vehicles/" .. part.model .. "/" .. part.model .. ".jbeam"))[part.model]
	for _, file in ipairs({part.model .. ".dae", "base.pc", "info.json", "main.materials.json"}) do read("Client/vehicles/" .. part.model .. "/" .. file) end
	local disc = {part = part, x = part.position[1] - X, y = part.position[2] - Y, radius = 0, rim = {}}
	local count, at, mover = 0, {}, false
	for _, node in ipairs(jbeam.nodes) do
		if node.group then mover = node.group == "mover" end
		if mover and node[1] then
			count, at[node[1]] = count + 1, node
			local r = math.sqrt(node[2] ^ 2 + node[3] ^ 2)
			disc.radius = math.max(disc.radius, r)
			assert(node[4] <= 0, "sticks out above the floor")
			if node[1]:find("^t") then table.insert(disc.rim, node) end
			inHall(disc.x + node[2], disc.y + node[3], node[4], "a disc")
		end
	end
	assert(part.type == "turntable" and part.position[3] == FLOOR and count <= 60 and #disc.rim == 24)
	-- closed: every edge is used once in both directions. On top the nodes are 3.1 m apart, 3.8 m along the diagonals
	local edges, area = {}, 0
	for _, t in ipairs(jbeam.triangles) do
		if #t == 3 and t[1] ~= "id1:" then
			for k = 1, 3 do
				local a, b = t[k], t[k % 3 + 1]
				assert(not edges[a .. ">" .. b], "two triangles on the same side of an edge")
				edges[a .. ">" .. b] = {b .. ">" .. a, at[a], at[b]}
			end
			local a, b, c = at[t[1]], at[t[2]], at[t[3]]
			if a[4] == 0 and b[4] == 0 and c[4] == 0 then
				local twice = (b[2] - a[2]) * (c[3] - a[3]) - (b[3] - a[3]) * (c[2] - a[2])
				assert(twice > 0, "a top triangle faces down")
				area = area + twice / 2
			end
		end
	end
	for _, edge in pairs(edges) do
		local a, b = edge[2], edge[3]
		assert(edges[edge[1]], "the disc isn't closed")
		if a[4] == 0 and b[4] == 0 then assert(math.sqrt((a[2] - b[2]) ^ 2 + (a[3] - b[3]) ^ 2) < 3.8, "nodes too far apart") end
	end
	assert(math.abs(area - 12 * disc.radius ^ 2 * math.sin(math.rad(15))) < 0.1, "holes in the top")
	for _, speed in ipairs({part.speedStart, part.speedEnd}) do
		assert(math.abs(speed) * disc.radius <= 4 and speed * speed * disc.radius <= 2.5, "too fast to stand on")
	end
	discs[i] = disc
end
for i, a in ipairs(discs) do
	for j, b in ipairs(discs) do
		if i ~= j then
			local distance = math.sqrt((a.x - b.x) ^ 2 + (a.y - b.y) ^ 2)
			assert(distance > a.radius + b.radius + 0.3, "discs touch")
			if distance < 30 then assert(a.part.speedStart * b.part.speedStart < 0, "neighbours turn the same way") end
		end
	end
end

-- The rim as it turns, over the slowest and the fastest full turn. It never comes within 0.29 m of a platform, and in
-- the middle and near the ends of every crossing the opening is at most 0.4 m wide
local function toSegment(px, py, ax, ay, bx, by)
	local dx, dy = bx - ax, by - ay
	local length = dx * dx + dy * dy
	local k = length > 0 and math.max(0, math.min(1, ((px - ax) * dx + (py - ay) * dy) / length)) or 0
	return math.sqrt((px - ax - k * dx) ^ 2 + (py - ay - k * dy) ^ 2)
end
local least, widest, crossings = math.huge, 0, 0
for _, disc in ipairs(discs) do
	local part, near = disc.part, {}
	for _, tile in ipairs(tiles) do
		if math.sqrt((tile.x - disc.x) ^ 2 + (tile.y - disc.y) ^ 2) < 25 then table.insert(near, tile) end
	end
	assert(#near == 4, "a disc connects four platforms")
	for _, tile in ipairs(near) do -- for every angle at once: the whole tile stays out of the circle of the rim
		for _, t in ipairs(tile.all) do
			for k = 0, 2 do
				local j = (3 * k + 3) % 9
				local gap = toSegment(disc.x, disc.y, t[3 * k + 1], t[3 * k + 2], t[j + 1], t[j + 2]) - disc.radius
				assert(gap > 0.29, "a disc touches a platform")
				least = math.min(least, gap)
			end
		end
	end
	for _, from in ipairs({0, part.speedUpTime}) do
		local turn = 2 * math.pi / math.abs(from == 0 and part.speedStart or part.speedEnd)
		local first = path.turntable(part, from)
		for step = 0, 200 do
			local angle = path.turntable(part, from + turn * step / 200)
			assert(step == 0 or (angle - first) * part.speedStart > 0, "turns the wrong way")
			for k, node in ipairs(disc.rim) do
				local x = disc.x + node[2] * math.cos(angle) - node[3] * math.sin(angle)
				local y = disc.y + node[2] * math.sin(angle) + node[3] * math.cos(angle)
				if k % 3 == 1 then assert(not floorAt(x, y), "the rim is in a platform") end
			end
			for _, tile in ipairs(near) do
				local towards = math.atan2(tile.y - disc.y, tile.x - disc.x)
				for _, aside in ipairs({-27, -14, 0, 14, 27}) do
					local a = towards + math.rad(aside)
					local between = (a - angle + math.pi / 24) % (math.pi / 12) - math.pi / 24 -- from the nearest corner
					local rim = disc.radius * math.cos(math.pi / 24) / math.cos(math.pi / 24 - math.abs(between))
					local reach = rim + 0.4
					assert(floorAt(disc.x + reach * math.cos(a), disc.y + reach * math.sin(a)) == tile, "the opening is too wide")
					crossings = crossings + 1
				end
			end
		end
	end
	for _, tile in ipairs(near) do -- the exact width at its widest: the middle of a side of the disc against the platform
		for aside = -28, 28 do
			local a, r = math.atan2(tile.y - disc.y, tile.x - disc.x) + math.rad(aside), disc.radius
			while not floorAt(disc.x + r * math.cos(a), disc.y + r * math.sin(a)) do r = r + 0.005 end
			widest = math.max(widest, r - disc.radius * math.cos(math.pi / 24))
		end
	end
end

for i, goal in ipairs(arena.goals) do
	local x, y = goal.x - X, goal.y - Y
	assert(math.abs(goal.z - FLOOR - 0.15) < 0.001 and carStands(x, y), "goal " .. i .. " isn't on a platform")
	for j = 1, i - 1 do assert(floorAt(x, y) ~= floorAt(arena.goals[j].x - X, arena.goals[j].y - Y), "two goals on a platform") end
end
for i, spawn in ipairs(arena.spawnLocations) do
	local x, y = spawn.x - X, spawn.y - Y
	assert(math.abs(spawn.z - FLOOR - 0.35) < 0.001 and carStands(x, y), "spawn " .. i .. " isn't on a platform")
	for _, disc in ipairs(discs) do
		assert(math.sqrt((x - disc.x) ^ 2 + (y - disc.y) ^ 2) > disc.radius + CAR + 1, "a disc reaches spawn " .. i)
	end
	for j = 1, i - 1 do
		local other = arena.spawnLocations[j]
		assert(math.sqrt((spawn.x - other.x) ^ 2 + (spawn.y - other.y) ^ 2) >= 5, "spawns too close together")
	end
end

-- The longest drive from the middle of any platform to any goal, over the middles of platforms and discs, plus a start in
-- the far corner of the platform. There is nothing to wait for: every crossing is always open
local function hops(from, to)
	local seen, now, count = {[from] = true}, {from}, 0
	while true do
		for _, tile in ipairs(now) do if tile == to then return count end end
		local after = {}
		for _, tile in ipairs(now) do
			for _, disc in ipairs(discs) do
				for _, other in ipairs(tiles) do
					local function near(t) return math.sqrt((t.x - disc.x) ^ 2 + (t.y - disc.y) ^ 2) < 25 end
					if near(tile) and near(other) and not seen[other] then
						seen[other] = true
						table.insert(after, other)
					end
				end
			end
		end
		assert(#after > 0, "a platform that can't be reached")
		now, count = after, count + 1
	end
end
local most = 0
for _, from in ipairs(tiles) do
	for _, to in ipairs(tiles) do most = math.max(most, hops(from, to)) end
end
local drive = 10.5 + most * 38 - DOME
assert(most == 2 and drive / 5 + 5 < arena.safezoneTime, "too far for the safezone time")
print(string.format("movingTurntables_test: ok (gap %.3f to %.3f m, %d crossings sampled, longest drive %.0f m in %d s)", least, widest, crossings, drive, arena.safezoneTime))
