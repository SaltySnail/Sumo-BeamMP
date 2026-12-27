-- Checks the arena FerryCrossing. Run from the repository root with Neovim: nvim -l tests/movingFerryCrossing_test.lua
-- SUMO_DATA: folder with the arenas.json to check, when the arena isn't in the one of the repository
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
local folder = "Server/Sumo/Data/arenas/FerryCrossing/"
local arena = assert(vim.json.decode(read((os.getenv("SUMO_DATA") or "Server/Sumo/Data") .. "/arenas.json")).FerryCrossing, "missing from arenas.json")
local parts = assert(SumoMovers.check(vim.json.decode(read(folder .. "moving.json"))))
assert(#parts == 4 and #arena.goals == 12 and #arena.spawnLocations == 16)

local function inHall(x, y, z) return x > -246 and x < 30 and y > 78 and y < 400 and z > 400 and z < 526 end

-- Everything as boxes seen from above: x0, x1, y0, y1 in m from the middle, and top above the floor
local objects, fixed, lights = {}, {}, 0
for line in read(folder .. "obstacles.prefab.json"):gmatch("[^\n]+") do
	local object = vim.json.decode(line)
	table.insert(objects, object)
	local p, s = object.position, object.scale
	if object.class == "PointLight" then
		lights = lights + 1
		assert(inHall(p[1], p[2], p[3]), "light outside the hall")
	end
	if object.shapeName then
		io.close(assert(io.open("Client" .. object.shapeName), object.shapeName))
		assert(object.collisionType == "Collision Mesh" and object.rotationMatrix[1] == 1 and object.rotationMatrix[5] == 1, "boxes below aren't turned")
		local x, y, z = p[1] - X, p[2] - Y, p[3] - FLOOR
		local box
		if object.shapeName:find("ind_platform_10x10") then -- the sizes of the collision meshes
			box = {x0 = x - 5.0062, x1 = x + 4.9467, y0 = y - 4.9763, y1 = y + 4.9763, top = z + 0.0738, bottom = z - 21.94}
		else
			assert(object.shapeName:find("buildingblock_concrete"), object.shapeName)
			box = {x0 = x - 2 * s[1], x1 = x + 2 * s[1], y0 = y - s[2] / 2, y1 = y + s[2] / 2, top = z + 2 * s[3], bottom = z}
		end
		assert(math.abs(box.top) < 0.001, "all floors are at the same height")
		assert(inHall(X + box.x0, Y + box.y0, FLOOR + box.bottom) and inHall(X + box.x1, Y + box.y1, FLOOR), "outside the hall")
		table.insert(fixed, box)
	end
end
assert(lights >= 10 and lights <= 18)
local function floorAt(x, y)
	for _, b in ipairs(fixed) do
		if x >= b.x0 - 0.06 and x <= b.x1 + 0.06 and y >= b.y0 - 0.06 and y <= b.y1 + 0.06 then return true end
	end
end
local function gap(a, b) -- 0 when they touch or overlap
	local dx, dy = math.max(0, a.x0 - b.x1, b.x0 - a.x1), math.max(0, a.y0 - b.y1, b.y0 - a.y1)
	return math.sqrt(dx * dx + dy * dy)
end

-- the ferries over full cycles, with their size from the jbeam
local half = {0, 0}
local prop = vim.json.decode(read("Client/vehicles/sumo_ferry_deck/sumo_ferry_deck.jbeam")).sumo_ferry_deck
local nodes = 0
for i, node in ipairs(prop.nodes) do
	if i > 1 and #node == 4 and node[1]:find("^[tb]%d") then
		nodes = nodes + 1
		half[1], half[2] = math.max(half[1], math.abs(node[2])), math.max(half[2], math.abs(node[3]))
	end
end
assert(nodes > 20 and nodes <= 60 and half[1] == half[2])
read("Client/vehicles/sumo_ferry_deck/sumo_ferry_deck.dae")
local function ferryAt(part, t)
	local moved, heading = path.at(part, t), math.rad(part.heading)
	local x, y = part.position[1] - X + moved * math.cos(heading), part.position[2] - Y + moved * math.sin(heading)
	return {x0 = x - half[1], x1 = x + half[1], y0 = y - half[2], y1 = y + half[2], x = x, y = y}
end
local wait, move = parts[1].wait, parts[1].move
local cycle = 2 * (wait + move)
for i, part in ipairs(parts) do
	assert(part.type == "slide" and part.model == "sumo_ferry_deck" and part.position[3] == FLOOR and part.phase == 0)
	assert(part.wait == wait and part.move == move)
	assert(part.travel / 2 * (math.pi / move) ^ 2 <= 2, "parked cars slide off")
	assert(part.travel / 2 * math.pi / move <= 5, "too fast")
end
local closest = math.huge
for t = 0, 2 * cycle, 0.05 do
	for i, part in ipairs(parts) do
		local ferry = ferryAt(part, t)
		for _, box in ipairs(fixed) do closest = math.min(closest, gap(ferry, box)) end
		for j = 1, i - 1 do closest = math.min(closest, gap(ferry, ferryAt(parts[j], t))) end
		for _, spawn in ipairs(arena.spawnLocations) do
			local x, y = spawn.x - X, spawn.y - Y
			assert(gap(ferry, {x0 = x, x1 = x, y0 = y, y1 = y}) > 5, "a ferry comes close to a spawn")
		end
	end
end
assert(closest >= 0.3, "a ferry comes too close to something: " .. closest)
for _, part in ipairs(parts) do -- at both ends it is flush with an island
	for _, t in ipairs({1, wait + move + 1}) do
		local ferry, nearest = ferryAt(part, t), math.huge
		for _, box in ipairs(fixed) do nearest = math.min(nearest, gap(ferry, box)) end
		assert(nearest < 0.4, "a ferry doesn't dock")
	end
end

local boxes = SumoReferee.bounds(objects, arena.goals)
local function out(x, y, z) return SumoReferee.isOutOfBounds(boxes, {x = X + x, y = Y + y, z = FLOOR + z}) end
for _, box in ipairs(fixed) do assert(not out(box.x0, box.y0, -1) and not out(box.x1, box.y1, 0.5), "still in") end
for t = 0, cycle, 1 do
	for _, part in ipairs(parts) do assert(not out(ferryAt(part, t).x, ferryAt(part, t).y, 0)) end
end
for x = -120, 120, 10 do
	for y = -120, 120, 10 do assert(out(x, y, -12) and out(x, y, -200), "fell off") end
end

for i, goal in ipairs(arena.goals) do
	local x, y = goal.x - X, goal.y - Y
	for _, d in ipairs({{0, 0}, {4, 4}, {-4, 4}, {4, -4}, {-4, -4}}) do assert(floorAt(x + d[1], y + d[2]), "goal " .. i .. " isn't on fixed floor") end
	assert(math.abs(goal.z - 0.15 - FLOOR) < 0.01)
end
for i, spawn in ipairs(arena.spawnLocations) do
	local x, y = spawn.x - X, spawn.y - Y
	for _, d in ipairs({{0, 0}, {2.5, 2.5}, {-2.5, 2.5}, {2.5, -2.5}, {-2.5, -2.5}}) do assert(floorAt(x + d[1], y + d[2]), "spawn " .. i) end
	assert(math.abs(spawn.z - 0.35 - FLOOR) < 0.01)
	for j = 1, i - 1 do
		local other = arena.spawnLocations[j]
		assert(math.sqrt((spawn.x - other.x) ^ 2 + (spawn.y - other.y) ^ 2) >= 5, "spawns too close together")
	end
end

-- How long it takes from every spawn and every goal to every goal, whenever the zone appears. Careful driving:
local ON_ISLAND, ON_BRIDGE, CORNER = 7, 6, 1.5 -- m/s, m/s, extra s for every corner of a bridge
local BOARD, REACT = 1.5, 1.5 -- s to drive on or off a ferry, s before you know where to go
local function quarter(k, x, y)
	for _ = 1, k do x, y = -y, x end
	return x, y
end
local points, edges = {}, {}
local function point(x, y) table.insert(points, {x = x, y = y}) edges[#points] = {} return #points end
local function link(a, b, speed, extra)
	local time = math.sqrt((points[a].x - points[b].x) ^ 2 + (points[a].y - points[b].y) ^ 2) / speed + (extra or 0)
	table.insert(edges[a], {to = b, time = time})
	table.insert(edges[b], {to = a, time = time})
end
local BRIDGE = 47 -- m from the middle
local islands, starts, goals = {}, {}, {}
for k = 0, 3 do islands[k] = {} end
local function islandOf(x, y) return x > 0 and (y > 0 and 0 or 3) or (y > 0 and 1 or 2) end
local function isPad(x, y) return math.abs(x) < 1 or math.abs(y) < 1 end
for k = 0, 3 do -- ferry and bridge k join islands k and k + 1, the first at +x, the second at -x
	local near, far = point(quarter(k, 11, 16)), point(quarter(k, -11, 16))
	table.insert(edges[near], {to = far, ferry = 0}) -- at the near island from 0 to wait
	table.insert(edges[far], {to = near, ferry = wait + move})
	local pad = point(quarter(k, 0, BRIDGE))
	for s = -1, 1, 2 do
		local corner, stub = point(quarter(k, s * 26, BRIDGE)), point(quarter(k, s * 26, 31))
		link(pad, corner, ON_BRIDGE, CORNER)
		link(corner, stub, ON_BRIDGE, CORNER)
		table.insert(islands[s == 1 and k or (k + 1) % 4], stub)
	end
	table.insert(islands[k], near)
	table.insert(islands[(k + 1) % 4], far)
	for _, goal in ipairs(arena.goals) do
		if math.abs(goal.x - X - points[pad].x) < 1 and math.abs(goal.y - Y - points[pad].y) < 1 then goals[#goals + 1] = pad starts[#starts + 1] = pad end
	end
end
for _, list in ipairs({arena.goals, arena.spawnLocations}) do
	for _, place in ipairs(list) do
		local x, y = place.x - X, place.y - Y
		if not isPad(x, y) then
			local id = point(x, y)
			table.insert(islands[islandOf(x, y)], id)
			table.insert(starts, id)
			if list == arena.goals then table.insert(goals, id) end
		end
	end
end
assert(#goals == 12 and #starts == 28)
for k = 0, 3 do
	for i, a in ipairs(islands[k]) do for j = 1, i - 1 do link(a, islands[k][j], ON_ISLAND) end end
end
local function arrivals(from, start, how) -- how: "ferry" is only ferries between islands, "bridge" only bridges, nil both
	local times, done = {[from] = start + REACT}, {}
	while true do
		local at
		for id, time in pairs(times) do if not done[id] and (not at or time < times[at]) then at = id end end
		if not at then return times end
		done[at] = true
		for _, edge in ipairs(edges[at]) do
			local arrival
			if edge.ferry then
				if how ~= "bridge" then -- the first one that is still there when you are on it
					local leaves = edge.ferry + wait
					leaves = leaves + math.max(0, math.ceil((times[at] + BOARD - leaves) / cycle)) * cycle
					arrival = leaves + move + BOARD
				end
			elseif not (how == "ferry" and at ~= from and isPad(points[at].x, points[at].y)) then -- never across a pad
				arrival = times[at] + edge.time
			end
			if arrival and arrival < (times[edge.to] or math.huge) then times[edge.to] = arrival end
		end
	end
end
local worst = {}
for _, how in ipairs({"both", "ferry", "bridge"}) do
	worst[how] = 0
	for start = 0, cycle, 0.5 do
		for _, from in ipairs(starts) do
			local times = arrivals(from, start, how)
			for _, goal in ipairs(goals) do worst[how] = math.max(worst[how], times[goal] - start) end
		end
	end
end
print(string.format("slowest trip: %.1f s, by ferry only %.1f s, by bridge only %.1f s, of %g s", worst.both, worst.ferry, worst.bridge, arena.safezoneTime))
assert(worst.both <= arena.safezoneTime - 5 and worst.bridge <= arena.safezoneTime and worst.ferry <= arena.safezoneTime)
print(string.format("movingFerryCrossing_test: ok, ferries stay %.2f m away from everything", closest))
