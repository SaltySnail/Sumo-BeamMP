-- Checks the arena Clockwork. Run from the repository root with Neovim: nvim -l tests/movingClockwork_test.lua
-- The floor comes from the collision mesh of the clock face, the hands from the nodes of their jbeams.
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
local sqrt, floor, cos, sin, abs = math.sqrt, math.floor, math.cos, math.sin, math.abs
local X, Y, FLOOR = -106.7, 230.6, 435 -- the middle
local CLEAR = 0.3 -- m between a part and anything else
local CAR = 1 -- m, half the width of a car
local SPEED = 8 -- m/s, how fast a car gets along on average, slow for Sumo
local folder = "Server/Sumo/Data/arenas/Clockwork/"
local arena = assert(vim.json.decode(read((os.getenv("SUMO_DATA") or "Server/Sumo/Data") .. "/arenas.json")).Clockwork, "missing from arenas.json")
local parts = assert(SumoMovers.check(vim.json.decode(read(folder .. "moving.json"))))
assert(#parts == 2 and #arena.goals >= 8 and #arena.spawnLocations >= 12)

local function inHall(x, y, z, what)
	assert(x >= -246 and x <= 30 and y >= 78 and y <= 400 and z >= 400 and z <= 526, what .. " is outside the hall")
end

-- the triangles of a static model, only its collision mesh when asked for
local function triangles(file, collision)
	local text, list = read(file), {}
	assert(text:find('name="Colmesh-1"', 1, true), file .. " has no collision mesh")
	for name, geometry in text:gmatch('<geometry id="[^"]*" name="([^"]*)">(.-)</geometry>') do
		if (name == "Colmesh-1") == collision then
			local numbers, points = geometry:match('<float_array id="[^"]*%-p%-a"[^>]*>([^<]*)<'), {}
			for x, y, z in numbers:gmatch("(%S+) (%S+) (%S+)") do table.insert(points, {tonumber(x), tonumber(y), tonumber(z)}) end
			for p in geometry:gmatch("<p>([^<]*)</p>") do
				local ids = {}
				for v in p:gmatch("(%d+) %d+ %d+") do table.insert(ids, v + 1) end
				for i = 1, #ids, 3 do table.insert(list, {points[ids[i]], points[ids[i + 1]], points[ids[i + 2]]}) end
			end
		end
	end
	assert(#list > 0)
	return list
end

-- closed: every edge is used as often in one direction as in the other, so nothing is open or inside out
local function assertClosed(list, name)
	local edges = {}
	local function key(p) return string.format("%.3f %.3f %.3f", p[1] + 0, p[2] + 0, p[3] + 0):gsub("%-0%.000", "0.000") end
	for _, t in ipairs(list) do
		for i = 1, 3 do
			local a, b = key(t[i]), key(t[i % 3 + 1])
			edges[a .. "|" .. b] = (edges[a .. "|" .. b] or 0) + 1
			edges[b .. "|" .. a] = (edges[b .. "|" .. a] or 0) - 1
		end
	end
	for edge, n in pairs(edges) do assert(n == 0, name .. " is open at " .. edge) end
	local volume = 0
	for _, t in ipairs(list) do
		local a, b, c = t[1], t[2], t[3]
		volume = volume + (a[1] * (b[2] * c[3] - b[3] * c[2]) + a[2] * (b[3] * c[1] - b[1] * c[3]) + a[3] * (b[1] * c[2] - b[2] * c[1])) / 6
	end
	assert(volume > 0, name .. " is inside out")
end

-- points on a list of triangles, at most "step" m apart
local function sample(list, step)
	local points = {}
	for _, t in ipairs(list) do
		local a, b, c = t[1], t[2], t[3]
		local longest = 0
		for i = 1, 3 do
			local p, q = t[i], t[i % 3 + 1]
			longest = math.max(longest, sqrt((p[1] - q[1]) ^ 2 + (p[2] - q[2]) ^ 2 + (p[3] - q[3]) ^ 2))
		end
		local n = math.ceil(longest / step)
		for i = 0, n do
			for j = 0, n - i do
				local p = {}
				for k = 1, 3 do p[k] = a[k] + (b[k] - a[k]) * i / n + (c[k] - a[k]) * j / n end
				table.insert(points, p)
			end
		end
	end
	return points
end

-- obstacles
local objects, solid, lights = {}, nil, 0
for line in read(folder .. "obstacles.prefab.json"):gmatch("[^\n]+") do
	local object = vim.json.decode(line)
	table.insert(objects, object)
	if object.class == "PointLight" then lights = lights + 1 inHall(object.position[1], object.position[2], object.position[3], "a light") end
	if object.shapeName then
		local list = triangles("Client" .. object.shapeName, object.collisionType ~= "None")
		local m, p, s = object.rotationMatrix, object.position, object.scale
		for _, t in ipairs(list) do
			for _, v in ipairs(t) do
				local x, y, z = v[1] * s[1], v[2] * s[2], v[3] * s[3]
				inHall(p[1] + x * m[1] + y * m[4] + z * m[7], p[2] + x * m[2] + y * m[5] + z * m[8], p[3] + x * m[3] + y * m[6] + z * m[9], object.shapeName)
			end
		end
		if object.collisionType ~= "None" then
			assert(not solid and p[1] == X and p[2] == Y and p[3] == FLOOR and m[1] == 1 and s[1] == 1, "the face is the only thing to drive on")
			solid = list
		end
	end
end
assert(lights >= 10 and lights <= 18, "lights")
local materials = vim.json.decode(read("Client/levels/sumo_dojo/main/MissionGroup/movingPack/main.materials.json"))
for _, name in ipairs({"face", "gear"}) do
	for material in read("Client/art/MovingPackAssets/clock_" .. name .. ".dae"):gmatch('<material id="[^"]*" name="([^"]*)"') do
		assert(materials[material] and materials[material].mapTo == material, material .. " has no definition")
	end
end

local shell = {} -- the hour blocks have no underside, they stand on the floor
for _, t in ipairs(solid) do
	local block = false
	for _, v in ipairs(t) do block = block or v[3] > 0 and v[1] ^ 2 + v[2] ^ 2 > 49 ^ 2 end
	if not block then table.insert(shell, t) end
end
assertClosed(shell, "the face")

-- floor: triangles at z = 0 that face up, in squares of 2 m. raised: everything that stands on it
local squares, raised = {}, {}
for _, t in ipairs(solid) do
	local a, b, c = t[1], t[2], t[3]
	local up = (b[1] - a[1]) * (c[2] - a[2]) - (b[2] - a[2]) * (c[1] - a[1])
	if a[3] == 0 and b[3] == 0 and c[3] == 0 and up > 0 then
		for i = floor(math.min(a[1], b[1], c[1]) / 2), floor(math.max(a[1], b[1], c[1]) / 2) do
			for j = floor(math.min(a[2], b[2], c[2]) / 2), floor(math.max(a[2], b[2], c[2]) / 2) do
				local key = i * 1000 + j
				squares[key] = squares[key] or {}
				table.insert(squares[key], t)
			end
		end
	elseif math.max(a[3], b[3], c[3]) > 0.01 then table.insert(raised, t) end
end
local function isFloor(x, y)
	for _, t in ipairs(squares[floor(x / 2) * 1000 + floor(y / 2)] or {}) do
		local inside = true
		for i = 1, 3 do
			local p, q = t[i], t[i % 3 + 1]
			if (q[1] - p[1]) * (y - p[2]) - (q[2] - p[2]) * (x - p[1]) < -1e-6 then inside = false break end
		end
		if inside then return true end
	end
	return false
end
local obstacles = sample(raised, 0.25)
assert(#obstacles > 100, "the axle and the hour blocks")
local function roomFor(x, y, radius) -- floor all around and nothing standing in the way
	for k = 0, 7 do
		if not isFloor(x + radius * cos(k * math.pi / 4), y + radius * sin(k * math.pi / 4)) then return false end
	end
	if not isFloor(x, y) then return false end
	for _, p in ipairs(obstacles) do
		if (p[1] - x) ^ 2 + (p[2] - y) ^ 2 < radius * radius then return false end
	end
	return true
end
-- between the spokes, in the slots and between the pads you fall
for _, spot in ipairs({{18, 30}, {18, 90}, {27, 30}, {27, 210}, {36, 15}, {36, 45}, {47, 45}}) do
	local a = math.rad(spot[2])
	assert(not isFloor(spot[1] * cos(a), spot[1] * sin(a)), "should be open")
end

-- goals and spawns
for i, goal in ipairs(arena.goals) do
	assert(abs(goal.z - FLOOR - 0.15) < 0.01 and roomFor(goal.x - X, goal.y - Y, 2), "goal " .. i)
	inHall(goal.x, goal.y, goal.z, "goal " .. i)
end
local boxes = SumoReferee.bounds(objects, arena.goals)
local function out(x, y, z) return SumoReferee.isOutOfBounds(boxes, {x = X + x, y = Y + y, z = FLOOR + z}) end
for x = -52, 52, 4 do
	for y = -52, 52, 4 do assert(not out(x, y, 0) and not out(x, y, 20) and out(x, y, -10) and out(x, y, -300), "out of bounds") end
end
assert(out(130, 0, -20) and out(0, -145, -20), "thrown far off")

-- the hands
local hands, furthest = {}, 0
for _, part in ipairs(parts) do
	assert(part.type == "turntable" and part.position[1] == X and part.position[2] == Y and part.position[3] == FLOOR)
	assert(part.speedStart < 0 and part.speedEnd < part.speedStart, "clockwise and faster and faster")
	local folderName = "Client/vehicles/" .. part.model .. "/"
	for _, file in ipairs({".dae", ".jbeam"}) do read(folderName .. part.model .. file) end
	read(folderName .. "base.pc")
	read(folderName .. "main.materials.json")
	local prop, nodes, list, count = vim.json.decode(read(folderName .. part.model .. ".jbeam"))[part.model], {}, {}, 0
	local far = 0
	for _, row in ipairs(prop.nodes) do
		if row[1] and type(row[2]) == "number" then
			nodes[row[1]] = {row[2], row[3], row[4]}
			if row[1]:match("^s%d") then
				count = count + 1
				far = math.max(far, sqrt(row[2] ^ 2 + row[3] ^ 2))
				assert(row[4] >= CLEAR, "scrapes over the floor")
			end
			inHall(X + row[2], Y + row[3], FLOOR + row[4], "a node")
		end
	end
	for i, row in ipairs(prop.triangles) do
		if i > 1 and row[1] then table.insert(list, {nodes[row[1]], nodes[row[2]], nodes[row[3]]}) end
	end
	assert(count <= 60, "nodes")
	assertClosed(list, part.model)
	assert(abs(part.speedStart) * far < 5.5 and abs(part.speedEnd) * far < 10.1, "tip speed")
	furthest = math.max(furthest, far)
	table.insert(hands, {part = part, far = far, points = sample(list, 0.6), coarse = sample(list, 1.2)})
end
for i, spawn in ipairs(arena.spawnLocations) do
	local x, y = spawn.x - X, spawn.y - Y
	assert(abs(spawn.z - FLOOR - 0.35) < 0.01 and roomFor(x, y, 1.6), "spawn " .. i)
	assert(sqrt(x * x + y * y) > furthest + 2.5 + CLEAR, "a hand reaches the car at spawn " .. i)
	for j = 1, i - 1 do
		local other = arena.spawnLocations[j]
		assert(sqrt((spawn.x - other.x) ^ 2 + (spawn.y - other.y) ^ 2) >= 5, "spawns too close together")
	end
end

-- Nothing touches, over the time in which each hand turned and the short one overtook the long one all the way round.
-- Between two points of a sample there are 1.2 m at most, so the real distance is up to 1.4 m less (0.7 m at each side).
local function turned(hand, t)
	local a, list = path.at(hand.part, t), {}
	local c, s = cos(a), sin(a)
	for i, p in ipairs(hand.coarse) do list[i] = {p[1] * c - p[2] * s, p[1] * s + p[2] * c, p[3]} end
	return list
end
local function nearest(a, b)
	local best = math.huge
	for i = 1, #a do
		local p = a[i]
		local x, y, z = p[1], p[2], p[3]
		for j = 1, #b do
			local q = b[j]
			local dx, dy, dz = x - q[1], y - q[2], z - q[3]
			local d = dx * dx + dy * dy + dz * dz
			if d < best then best = d end
		end
	end
	return sqrt(best)
end
local axle, blocks = {}, {}
for _, p in ipairs(obstacles) do table.insert(p[1] ^ 2 + p[2] ^ 2 < 100 and axle or blocks, p) end
local toHand, toAxle, toBlock = math.huge, math.huge, math.huge
for t = 0, 42, 0.5 do
	local short, long = turned(hands[1], t), turned(hands[2], t)
	toHand = math.min(toHand, nearest(short, long))
	if t % 1 == 0 then toAxle = math.min(toAxle, nearest(short, axle), nearest(long, axle)) toBlock = math.min(toBlock, nearest(long, blocks)) end
end
for _, hand in ipairs(hands) do assert(abs(path.at(hand.part, 42) - path.at(hand.part, 0)) > 2 * math.pi, "a full turn") end
assert(abs((path.at(parts[1], 42) - path.at(parts[2], 42)) - (path.at(parts[1], 0) - path.at(parts[2], 0))) > 2 * math.pi)
assert(toHand > 1.4 + CLEAR and toBlock > 5, "the hands stay apart")
-- the axle is round and so is the way of the hands: exact from radius and height alone
local tight = math.huge
for _, hand in ipairs(hands) do
	for _, p in ipairs(hand.points) do
		local r = sqrt(p[1] ^ 2 + p[2] ^ 2)
		tight = math.min(tight, sqrt(math.max(0, r - 2) ^ 2 + math.max(0, p[3] - 2.8) ^ 2))
	end
end
assert(tight >= CLEAR and toAxle >= CLEAR, "the hands stay clear of the axle: " .. tight)

-- Can a car get to every goal in time? On a grid of 1 m: where a car can be at every moment, at SPEED on average, when it
-- never touches a hand and stays CAR m from every edge. From every spawn and every goal, at several moments of a long round.
local cells, at = {}, {}
for x = -52, 52 do
	for y = -52, 52 do
		if roomFor(x, y, CAR) then
			table.insert(cells, {x = x, y = y, r = sqrt(x * x + y * y), a = math.atan2(y, x)})
			at[x * 1000 + y] = #cells
		end
	end
end
for _, cell in ipairs(cells) do
	cell.near = {}
	for _, d in ipairs({{1, 0}, {0, 1}, {-1, 0}, {0, -1}, {1, 1}, {-1, 1}, {-1, -1}, {1, -1}}) do
		table.insert(cell.near, at[(cell.x + d[1]) * 1000 + cell.y + d[2]] or 0)
	end
end
-- per degree and half metre: a hand comes within 2 m of the middle of a car there
for _, hand in ipairs(hands) do
	hand.blocks = {}
	local low = {}
	for _, p in ipairs(hand.points) do if p[3] < 1.8 then table.insert(low, p) end end
	for r = 0, 110 do
		local close = {}
		for _, p in ipairs(low) do if abs(sqrt(p[1] ^ 2 + p[2] ^ 2) - r / 2) < 2 then table.insert(close, p) end end
		for a = 0, 359 do
			local x, y = r / 2 * cos(math.rad(a)), r / 2 * sin(math.rad(a))
			for _, p in ipairs(close) do
				if (p[1] - x) ^ 2 + (p[2] - y) ^ 2 < 2 ^ 2 then hand.blocks[r * 360 + a] = true break end
			end
		end
	end
end
local function blocked(cell, a1, a2)
	local r = floor(cell.r * 2 + 0.5) * 360
	return hands[1].blocks[r + floor(math.deg(cell.a - a1) + 0.5) % 360] or hands[2].blocks[r + floor(math.deg(cell.a - a2) + 0.5) % 360]
end
local function cellsNear(x, y, radius)
	local list = {}
	for i, cell in ipairs(cells) do if (cell.x - x) ^ 2 + (cell.y - y) ^ 2 <= radius * radius then table.insert(list, i) end end
	assert(#list > 0)
	return list
end
local targets = {}
for i, goal in ipairs(arena.goals) do targets[i] = cellsNear(goal.x - X, goal.y - Y, 3) end
local STEP = 1 / SPEED
local function travel(from, start) -- seconds until the last goal can be reached, and which one that is
	local here, list, left, t = {}, {}, #targets, 0
	local a1, a2 = path.at(parts[1], start), path.at(parts[2], start)
	for _, i in ipairs(from) do if not blocked(cells[i], a1, a2) then here[i] = true table.insert(list, i) end end
	local done, last = {}, 0
	local odd = false
	while true do
		for g, target in ipairs(targets) do
			if not done[g] then
				for _, i in ipairs(target) do if here[i] then done[g], last, left = true, g, left - 1 break end end
			end
		end
		if left == 0 then return t, last end
		if t > 120 then return math.huge, 0 end
		t, odd = t + STEP, not odd
		a1, a2 = path.at(parts[1], start + t), path.at(parts[2], start + t)
		local new, newList = {}, {}
		local function add(i)
			if i > 0 and new[i] == nil then
				new[i] = not blocked(cells[i], a1, a2)
				if new[i] then table.insert(newList, i) end
			end
		end
		for _, i in ipairs(list) do
			add(i)
			local near = cells[i].near
			for k = 1, odd and 8 or 4 do add(near[k]) end -- diagonal every other step
		end
		for i, free in pairs(new) do if not free then new[i] = nil end end
		here, list = new, newList
	end
end
local worst, worstText = 0, ""
local function try(name, x, y, radius, start)
	local time, goal = travel(cellsNear(x, y, radius), start)
	if time > worst then worst, worstText = time, string.format("%s to goal %d, starting at %g s", name, goal, start) end
end
for i, spawn in ipairs(arena.spawnLocations) do
	for _, start in ipairs({0, 7, 300, 303}) do try("spawn " .. i, spawn.x - X, spawn.y - Y, 1, start) end
end
for i, goal in ipairs(arena.goals) do
	for _, start in ipairs({0, 5, 11, 35, 70, 105, 210, 245, 300, 303, 307, 313}) do try("goal " .. i, goal.x - X, goal.y - Y, 5, start) end -- somewhere in the last zone
end
assert(worst <= arena.safezoneTime * 0.75, "too far: " .. worst .. " s, " .. worstText)
print(string.format("nearest: hand to hand %.2f m, hand to axle %.2f m, hand to hour block %.2f m", toHand, tight, toBlock))
print(string.format("slowest way: %.1f of %d s, %s", worst, arena.safezoneTime, worstText))
print("movingClockwork_test: ok")
