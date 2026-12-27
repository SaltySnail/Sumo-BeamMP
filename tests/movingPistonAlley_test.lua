-- Checks the arena PistonAlley. Run from the repository root with Neovim: nvim -l tests/movingPistonAlley_test.lua
-- SUMO_DATA: another Data folder to take arenas.json from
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
local CLEAR = 0.3 -- m between a moving part and anything else
local folder = "Server/Sumo/Data/arenas/PistonAlley/"
local arena = assert(vim.json.decode(read((os.getenv("SUMO_DATA") or "Server/Sumo/Data") .. "/arenas.json")).PistonAlley, "missing from arenas.json")
local parts = assert(SumoMovers.check(vim.json.decode(read(folder .. "moving.json"))))
assert(#parts == 5 and #arena.goals >= 8 and #arena.spawnLocations >= 12)

-- Everything solid as boxes {x0, x1, y0, y1, z0, z1} around the middle; nothing in this arena is turned
local objects, solid, platforms, lights = {}, {}, {}, 0
for line in read(folder .. "obstacles.prefab.json"):gmatch("[^\n]+") do
	local object = vim.json.decode(line)
	table.insert(objects, object)
	if object.class == "PointLight" then lights = lights + 1 end
	if object.shapeName then
		io.close(assert(io.open("Client" .. object.shapeName), object.shapeName))
		local m, s = object.rotationMatrix, object.scale
		assert(m[1] == 1 and m[5] == 1 and m[9] == 1, "turned")
		local x, y, z = object.position[1] - X, object.position[2] - Y, object.position[3] - FLOOR
		local box
		if object.shapeName:find("ind_platform_10x10", 1, true) then
			box = {x - 5.007, x + 4.947, y - 4.977, y + 4.977, z - 22.13, z + 0.0738} -- measured in the model
			table.insert(platforms, box)
		else
			assert(object.shapeName:find("buildingblock_concrete", 1, true), "unknown size: " .. object.shapeName)
			box = {x - 2 * s[1], x + 2 * s[1], y - 0.5 * s[2], y + 0.5 * s[2], z, z + 2 * s[3]}
		end
		table.insert(solid, box)
	end
end
assert(#platforms == 36 and lights >= 10 and lights <= 18, #platforms .. " platforms, " .. lights .. " lights")
for _, b in ipairs(solid) do
	assert(X + b[1] > -246 and X + b[2] < 30 and Y + b[3] > 78 and Y + b[4] < 400 and FLOOR + b[5] > 400 and FLOOR + b[6] < 526, "outside the hall")
end

local function onFloor(x, y, z, margin)
	for _, p in ipairs(platforms) do
		if x >= p[1] + margin and x <= p[2] - margin and y >= p[3] + margin and y <= p[4] - margin then return math.abs(p[6] - z) < 0.01 end
	end
	return false
end
local function inCore(x, y) return math.abs(x) < 20 and math.abs(y) < 4 end

-- The ram as its own files describe it
local ram = {math.huge, -math.huge, math.huge, -math.huge, math.huge, -math.huge}
local nodes, group, count = {}, nil, 0
for _, row in ipairs(vim.json.decode(read("Client/vehicles/sumo_piston_ram/sumo_piston_ram.jbeam")).sumo_piston_ram.nodes) do
	if row.group then group = row.group end
	if group == "mover" and row[1] and row[1] ~= "id" then
		nodes[row[1]], count = {row[2], row[3], row[4]}, count + 1
		for k = 1, 3 do ram[2 * k - 1], ram[2 * k] = math.min(ram[2 * k - 1], row[k + 1]), math.max(ram[2 * k], row[k + 1]) end
	end
end
assert(count > 0 and count <= 60)
local volume, edges = 0, {}
for _, t in ipairs(vim.json.decode(read("Client/vehicles/sumo_piston_ram/sumo_piston_ram.jbeam")).sumo_piston_ram.triangles) do
	local a, b, c = nodes[t[1]], nodes[t[2]], nodes[t[3]]
	if a then
		volume = volume + (a[1] * (b[2] * c[3] - b[3] * c[2]) + a[2] * (b[3] * c[1] - b[1] * c[3]) + a[3] * (b[1] * c[2] - b[2] * c[1])) / 6
		for _, e in ipairs({{t[1], t[2]}, {t[2], t[3]}, {t[3], t[1]}}) do
			assert(not edges[e[1] .. ">" .. e[2]], "two triangles use an edge the same way")
			edges[e[1] .. ">" .. e[2]] = true
		end
	end
end
for e in pairs(edges) do assert(edges[e:gsub("(.+)>(.+)", "%2>%1")], "the ram isn't closed") end
assert(math.abs(volume - (ram[2] - ram[1]) * (ram[4] - ram[3]) * (ram[6] - ram[5])) < 0.001, "triangles face inwards")
for _, name in ipairs({"sumo_piston_ram.dae", "main.materials.json", "info.json", "base.pc"}) do read("Client/vehicles/sumo_piston_ram/" .. name) end

local function boxOf(part, out) -- the ram as a box when it is this far out
	assert(part.type == "slide" and part.model == "sumo_piston_ram" and math.abs(part.heading) == 90)
	local side = part.heading / 90
	local x, y, z = part.position[1] - X, part.position[2] - Y, part.position[3] - FLOOR
	local a, b = y + side * (ram[1] + out), y + side * (ram[2] + out)
	return {x + ram[3], x + ram[4], math.min(a, b), math.max(a, b), z + ram[5], z + ram[6]}
end
local function apart(a, b) -- the largest distance along one axis, negative if they overlap
	return math.max(b[1] - a[2], a[1] - b[2], b[3] - a[4], a[3] - b[4], b[5] - a[6], a[5] - b[6])
end

local first = parts[1]
local cycle = 2 * (first.wait + first.move)
local fastest, last = 0, {}
for t = 0, 2 * cycle, 0.02 do
	local boxes = {}
	for i, part in ipairs(parts) do
		assert(part.wait == first.wait and part.move == first.move and part.travel == first.travel)
		local out, speed = path.at(part, t)
		if last[i] then fastest = math.max(fastest, math.abs(out - last[i]) / 0.02) end
		assert(math.abs(speed) < 8)
		last[i], boxes[i] = out, boxOf(part, out)
		for _, b in ipairs(solid) do assert(apart(boxes[i], b) >= CLEAR - 1e-3, "ram " .. i .. " touches something at " .. t) end
		for j = 1, i - 1 do assert(apart(boxes[i], boxes[j]) >= CLEAR, "rams touch") end
	end
end
assert(fastest > 5 and fastest < 8, "top speed " .. fastest)

for i, part in ipairs(parts) do
	local side, x = part.heading / 90, part.position[1] - X
	local inside, out = boxOf(part, 0), boxOf(part, part.travel)
	local nose, tail = side > 0 and out[4] or -out[3], side > 0 and out[3] or -out[4]
	assert(math.abs((side > 0 and inside[4] or -inside[3]) - 4) < 1e-3, "retracted it is level with the wall of the core")
	assert(tail < 4 - 1, "the tail stays in the core")
	-- the middle of a car pushed sideways (1.7 m wide or more) ends past the edge, and the car can't pass a ram that is out
	assert(nose + 0.85 > 9.977 + 0.3 and 9.977 - nose < 1, "ram " .. i .. " doesn't clear its lane")
	assert(onFloor(x, side * 9.9, 0, 0) and not onFloor(x, side * 10.5, 0, 0) and not onFloor(x, side * 19, 0, 0), "no open edge")
end

local boxes = SumoReferee.bounds(objects, arena.goals)
local function outside(x, y, z) return SumoReferee.isOutOfBounds(boxes, {x = X + x, y = Y + y, z = FLOOR + z}) end
assert(not outside(0, 7, 0.5) and not outside(35, 25, 0.5) and not outside(0, 0, 30) and not outside(0, 15, -5), "still in")
assert(outside(0, 15, -10) and outside(-20, -15, -12) and outside(60, 0, -30) and outside(0, 0, -300), "fell off")

for i, goal in ipairs(arena.goals) do
	local x, y = goal.x - X, goal.y - Y
	assert(onFloor(x, y, goal.z - 0.15 - FLOOR, 0) or onFloor(x + 0.1, y + 0.1, goal.z - 0.15 - FLOOR, 0), "goal " .. i .. " isn't on a platform")
	assert(not inCore(x, y) or math.abs(x) > 20)
end
for i, spawn in ipairs(arena.spawnLocations) do
	local x, y = spawn.x - X, spawn.y - Y
	assert(onFloor(x, y, spawn.z - 0.35 - FLOOR, 2.3), "spawn " .. i)
	for _, part in ipairs(parts) do
		for out = 0, part.travel, 0.5 do
			local b = boxOf(part, out)
			assert(math.max(b[1] - x, x - b[2], b[3] - y, y - b[4]) > 5, "a ram reaches spawn " .. i)
		end
	end
	for j = 1, i - 1 do
		local other = arena.spawnLocations[j]
		assert(math.sqrt((spawn.x - other.x) ^ 2 + (spawn.y - other.y) ^ 2) >= 5 - 1e-3, "spawns too close together")
	end
end

-- Can everyone get to every goal in time? A calm driver: 2 s to react, 7 m/s on average, stops at every ram, starts to
-- cross when it can be done with the ram fully inside: 9 m from standstill at 3 m/s2, in front of the ram from 0.7 to 2.4 s.
local SPEED, REACT, CROSS = 7, 2, 2.5
local function crossed(part, t) -- when he is past it if he arrives at t
	for wait = 0, cycle, 0.05 do
		local free = true
		for dt = 0.7, 2.4, 0.1 do free = free and path.at(part, t + wait + dt) < 0.3 end
		if free then return t + wait + CROSS end
	end
	error("a ram never lets anyone past")
end
local points, links = {}, {}
local function link(a, b, part)
	for _, p in ipairs({a, b}) do points[p[1] .. "," .. p[2]] = p end
	table.insert(links, {a, b, part})
end
for _, x in ipairs({-35, 35}) do
	for y = -25, 15, 10 do link({x, y}, {x, y + 10}) end
	local s = x / 35
	for _, y in ipairs({-25, 25}) do link({x, y}, {25 * s, y}) link({25 * s, y}, {0, y}) end
	for _, y in ipairs({-7, 7}) do
		link({x, y > 0 and 5 or -5}, {30 * s, 0})
		link({x, y > 0 and 5 or -5}, {22 * s, y})
		link({30 * s, 0}, {22 * s, y})
	end
end
for _, y in ipairs({-7, 7}) do
	local rams = {}
	for _, part in ipairs(parts) do if part.heading * y > 0 then table.insert(rams, part) end end
	table.sort(rams, function(a, b) return a.position[1] < b.position[1] end)
	local at, stops = {-22, y}, {}
	for _, goal in ipairs(arena.goals) do if math.abs(goal.y - Y - y) < 0.01 then table.insert(stops, math.floor(goal.x - X + 0.5)) end end
	for i, part in ipairs(rams) do
		local x = math.floor(part.position[1] - X + 0.5)
		link(at, {x - 4.5, y})
		link({x - 4.5, y}, {x + 4.5, y}, part)
		at = {x + 4.5, y}
		if stops[i] then link(at, {stops[i], y}) at = {stops[i], y} end
	end
	link(at, {22, y})
end
local function arrivals(from, t)
	local when, changed = {[from] = t}, true
	while changed do
		changed = false
		for _, l in ipairs(links) do
			for way = 0, 1 do
				local a, b = l[1 + way], l[2 - way]
				local ka, kb = a[1] .. "," .. a[2], b[1] .. "," .. b[2]
				if when[ka] then
					local there = l[3] and crossed(l[3], when[ka]) or when[ka] + math.sqrt((a[1] - b[1]) ^ 2 + (a[2] - b[2]) ^ 2) / SPEED
					if there < (when[kb] or math.huge) - 1e-6 then when[kb], changed = there, true end
				end
			end
		end
	end
	return when
end
local worst, story = 0, ""
for from in pairs(points) do -- not only the spawns: after the first zone you can be anywhere
	for start = 0, cycle, 0.4 do
		local when = arrivals(from, start + REACT)
		for _, goal in ipairs(arena.goals) do
			local to = math.floor(goal.x - X + 0.5) .. "," .. math.floor(goal.y - Y + 0.5)
			local took = assert(when[to], "no road to " .. to) - start
			if took > worst then worst, story = took, from .. " to " .. to end
		end
	end
end
assert(worst < arena.safezoneTime - 3, string.format("%.1f s from %s", worst, story))

-- the rhythm: at a steady 6.5 m/s along the outer half of a lane nobody has to stop, eastwards in the north, westwards in the south
for _, side in ipairs({1, -1}) do
	local passes = false
	for start = 0, cycle, 0.05 do
		local free = true
		for t = 0, 60 / 6.5, 0.02 do
			local x = side * (-30 + 6.5 * t)
			for _, part in ipairs(parts) do
				if part.heading == 90 * side then free = free and apart(boxOf(part, (path.at(part, start + t))), {x - 2.25, x + 2.25, math.min(side * 6.5, side * 8.5), math.max(side * 6.5, side * 8.5), 0, 1.5}) > 0 end
			end
		end
		passes = passes or free
	end
	assert(passes, "no green wave")
end
print(string.format("movingPistonAlley_test: ok (top speed %.1f m/s, worst drive %.1f of %d s: %s)", fastest, worst, arena.safezoneTime, story))
