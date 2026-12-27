-- Checks the test arena MoverTestbed against the rules of tools/moving/README.md, and the spots file of its in-game test.
-- Run from the repository root with Neovim: nvim -l tests/movertestbed_test.lua
-- Made by tools/movertestbed/build_parts.py and build_arena.py.
package.path = "Client/lua/common/?.lua;" .. package.path
local path = require("sumoMoverPath")
dofile("Server/Sumo/SumoReferee.lua")
dofile("Server/Sumo/SumoMovers.lua")
local pi, cos, sin, abs, sqrt, min, max = math.pi, math.cos, math.sin, math.abs, math.sqrt, math.min, math.max
local function read(name)
	local file = assert(io.open(name, "rb"), name .. " is missing")
	local text = file:read("*a")
	file:close()
	return text
end
local checks = 0
local function check(ok, message)
	checks = checks + 1
	if not ok then error(message, 2) end
end

local X, Y, FLOOR = -106.7, 230.6, 435 -- the middle
local HALL = {x = {-246, 30}, y = {78, 400}, z = {400, 526}}
local CAR_REACH = 3.0 -- m from a car's middle to its corners (2.46), and some more
local folder = "Server/Sumo/Data/arenas/MoverTestbed/"
local arena = assert(vim.json.decode(read("Server/Sumo/Data/arenas.json")).MoverTestbed, "missing from arenas.json")
local raw = vim.json.decode(read(folder .. "moving.json"))
local parts = assert(SumoMovers.check(raw))
local spots = vim.json.decode(read("tools/movertestbed/spots/MoverTestbed.json")).cars
local ZONES = {"arm", "lift", "slide", "turntable", "hammer", "seesaw"} -- in the order of moving.json
local function inHall(x, y, z)
	return x >= HALL.x[1] and x <= HALL.x[2] and y >= HALL.y[1] and y <= HALL.y[2] and z >= HALL.z[1] and z <= HALL.z[2]
end

-- the vote picture, made by tools/moving/render.py: a JPEG of 640 x 360
local picture = read(folder .. "picture.jpg")
check(picture:sub(1, 3) == "\255\216\255", "picture.jpg is no JPEG")
local at, width, height = 3, nil, nil
while not width do -- from block to block until the one with the size
	local marker, high, low = picture:byte(at + 1, at + 3)
	assert(picture:byte(at) == 255 and marker and low, "picture.jpg has no size")
	if marker >= 0xC0 and marker <= 0xC2 then
		local h1, h2, w1, w2 = picture:byte(at + 5, at + 8)
		width, height = w1 * 256 + w2, h1 * 256 + h2
	end
	at = at + 2 + high * 256 + low
end
check(width == 640 and height == 360, "picture.jpg is " .. width .. " x " .. height .. ", not 640 x 360")

-- the parts
check(#parts == 6 and #parts <= SumoMovers.MAX_PARTS, "six parts")
local kinds = {"arm", "lift", "slide", "turntable", "swing", "swing"}
for i, part in ipairs(parts) do
	check(part.type == kinds[i], "part " .. i .. " is a " .. kinds[i])
	check(inHall(part.position[1], part.position[2], part.position[3]), "part " .. i .. " is outside the hall")
end
check(parts[5].model == "sumo_testbed_hammer" and parts[6].model == "sumo_testbed_seesaw", "the hammer and then the seesaw")
check(arena.safezoneTime == 60, "safezoneTime is 60")

-- the props: nodes and triangles of the part that moves
local MODELS = {arm = "sumo_arm", lift = "sumo_lift"}
local props = {}
local function loadProp(model)
	if props[model] then return props[model] end
	local name = "Client/vehicles/" .. model .. "/"
	for _, file in ipairs({model .. ".jbeam", model .. ".dae", "base.pc", "info.json", "main.materials.json"}) do io.close(assert(io.open(name .. file), name .. file)) end
	local jbeam = vim.json.decode(read(name .. model .. ".jbeam"))[model]
	local nodes, group, count = {}, "", 0
	for i = 2, #jbeam.nodes do
		local row = jbeam.nodes[i]
		if row[1] == nil then group = row.group or group
		elseif group == "mover" then nodes[row[1]] = {row[2], row[3], row[4]}; count = count + 1 end
	end
	local triangles = {}
	for i = 2, #jbeam.triangles do
		local row = jbeam.triangles[i]
		if row[1] ~= nil then table.insert(triangles, {row[1], row[2], row[3]}) end
	end
	-- sample points on its surface: nodes, and points spread over every triangle
	local points = {}
	for _, p in pairs(nodes) do table.insert(points, p) end
	local n = 4
	for _, t in ipairs(triangles) do
		local a, b, c = nodes[t[1]], nodes[t[2]], nodes[t[3]]
		for i = 0, n do
			for j = 0, n - i do
				local u, v, w = i / n, j / n, (n - i - j) / n
				table.insert(points, {a[1] * u + b[1] * v + c[1] * w, a[2] * u + b[2] * v + c[2] * w, a[3] * u + b[3] * v + c[3] * w})
			end
		end
	end
	props[model] = {nodes = nodes, count = count, triangles = triangles, points = points}
	return props[model]
end
for _, part in ipairs(parts) do part.prop = loadProp(part.model or MODELS[part.type]) end

-- Where a point of the model is when the part is in this state (see lua/vehicle/extensions/sumoMover.lua)
local function place(part, state, p)
	local x, y, z = p[1], p[2], p[3]
	local angle = math.rad(part.heading or 0)
	if path.TURNS[part.type] then angle = state
	elseif part.type == "lift" then z = z + state
	elseif part.type == "swing" then y, z = y * cos(state) - z * sin(state), y * sin(state) + z * cos(state) end
	local c, s = cos(angle), sin(angle)
	x, y = x * c - y * s, x * s + y * c
	if part.type == "slide" then x, y = x + state * c, y + state * s end
	return part.position[1] + x, part.position[2] + y, part.position[3] + z
end
local function unplace(part, state, wx, wy, wz) -- the other way round
	local x, y, z = wx - part.position[1], wy - part.position[2], wz - part.position[3]
	local angle = math.rad(part.heading or 0)
	if path.TURNS[part.type] then angle = state end
	local c, s = cos(angle), sin(angle)
	if part.type == "slide" then x, y = x - state * c, y - state * s end
	x, y = x * c + y * s, y * c - x * s
	if part.type == "lift" then z = z - state
	elseif part.type == "swing" then y, z = y * cos(state) + z * sin(state), z * cos(state) - y * sin(state) end
	return x, y, z
end
-- every state the part can be in
local function states(part)
	local list = {(path.at(part, nil))}
	local steps = 72
	for k = 0, steps do
		if path.TURNS[part.type] then table.insert(list, 2 * pi * k / steps)
		elseif part.type == "swing" then table.insert(list, math.rad(part.angle) * (2 * k / steps - 1))
		else table.insert(list, part.travel * k / steps) end
	end
	return list
end
-- the swept points of every part, around which nothing may be
for i, part in ipairs(parts) do
	local swept = {}
	for _, state in ipairs(states(part)) do
		for _, p in ipairs(part.prop.points) do
			local x, y, z = place(part, state, p)
			check(inHall(x, y, z), "part " .. i .. " leaves the hall")
			table.insert(swept, {x, y, z})
		end
	end
	part.swept = swept
end
local function horizontalReach(part, x, y) -- how close the part ever comes to this spot, horizontally
	local best = math.huge
	for _, p in ipairs(part.swept) do best = min(best, (p[1] - x) ^ 2 + (p[2] - y) ^ 2) end
	return sqrt(best)
end

-- the props' rules: few nodes, closed, counterclockwise from outside, nodes close together where cars touch
local TOUCHED = { -- which nodes a car touches
	sumo_testbed_slide = function(p) return abs(p[3]) < 1e-6 end,
	sumo_testbed_turntable = function(p) return abs(p[3]) < 1e-6 end,
	sumo_testbed_seesaw = function(p) return abs(p[3]) < 1e-6 end,
	sumo_testbed_hammer = function(p) return p[3] < -8 + 1.4 + 1e-6 end, -- the head
}
for model, touched in pairs(TOUCHED) do
	local prop = loadProp(model)
	check(prop.count <= 60, model .. " has more than 60 nodes")
	local edges = {}
	for _, t in ipairs(prop.triangles) do
		for k = 1, 3 do
			local a, b = t[k], t[k % 3 + 1]
			local key = a .. ">" .. b
			check(not edges[key], model .. ": edge " .. key .. " is used twice the same way, a triangle is turned over")
			edges[key] = {a, b}
		end
		-- a triangle a car touches: its two shorter sides at most 2.5 m (the long one is the diagonal of a square of the grid)
		local p, q, r = prop.nodes[t[1]], prop.nodes[t[2]], prop.nodes[t[3]]
		if touched(p) and touched(q) and touched(r) then
			local function length(u, v) return sqrt((u[1] - v[1]) ^ 2 + (u[2] - v[2]) ^ 2 + (u[3] - v[3]) ^ 2) end
			local sides = {length(p, q), length(q, r), length(r, p)}
			table.sort(sides)
			check(sides[2] <= 2.5 + 1e-6, model .. ": nodes more than 2.5 m apart where cars touch it")
		end
	end
	for _, e in pairs(edges) do check(edges[e[2] .. ">" .. e[1]], model .. " is not closed at " .. e[1] .. "-" .. e[2]) end
	-- every closed piece encloses a positive volume, so its triangles point outwards
	local piece, pieces = {}, 0
	for id in pairs(prop.nodes) do
		if not piece[id] then
			pieces = pieces + 1
			local queue = {id}
			piece[id] = pieces
			while #queue > 0 do
				local a = table.remove(queue)
				for _, e in pairs(edges) do
					if e[1] == a and not piece[e[2]] then piece[e[2]] = pieces; table.insert(queue, e[2]) end
				end
			end
		end
	end
	local volume = {}
	for _, t in ipairs(prop.triangles) do
		local a, b, c = prop.nodes[t[1]], prop.nodes[t[2]], prop.nodes[t[3]]
		local v = (a[1] * (b[2] * c[3] - b[3] * c[2]) - a[2] * (b[1] * c[3] - b[3] * c[1]) + a[3] * (b[1] * c[2] - b[2] * c[1])) / 6
		volume[piece[t[1]]] = (volume[piece[t[1]]] or 0) + v
	end
	for k = 1, pieces do check((volume[k] or 0) > 0.1, model .. ": piece " .. k .. " is inside out or empty") end
end

-- the obstacles
local objects, platforms, blocks, lights = {}, {}, {}, 0
local markers = {}
for line in read(folder .. "obstacles.prefab.json"):gmatch("[^\n]+") do
	local object = vim.json.decode(line)
	table.insert(objects, object)
	if object.class == "PointLight" then lights = lights + 1 end
	if object.class == "TSStatic" or object.class == "PointLight" then
		local zone = tostring(object.name):match("^testbed_(%a+)_%a+_%d+$")
		check(zone and vim.tbl_contains(ZONES, zone), "obstacle without its zone in its name: " .. tostring(object.name))
		check(inHall(object.position[1], object.position[2], object.position[3]), object.name .. " is outside the hall")
		if tostring(object.name):find("_marker_") then markers[zone] = (markers[zone] or 0) + 1 end
	end
	if object.shapeName then io.close(assert(io.open("Client" .. object.shapeName), object.shapeName)) end
	local m = object.rotationMatrix
	if m then check(m[1] == 1 and m[5] == 1 and m[9] == 1, object.name .. " is turned") end
	if (object.shapeName or ""):find("ind_platform_10x10") then
		table.insert(platforms, {x = object.position[1], y = object.position[2], z = object.position[3] + 0.0738})
		table.insert(blocks, {object.position[1] - 5, object.position[2] - 5, object.position[3] + 0.0738 - 22, object.position[1] + 5, object.position[2] + 5, object.position[3] + 0.0738})
	elseif (object.shapeName or ""):find("buildingblock_concrete") then -- 4 x 1 x 2 m, standing on its origin
		local p, s = object.position, object.scale
		table.insert(blocks, {p[1] - 2 * s[1], p[2] - s[2] / 2, p[3], p[1] + 2 * s[1], p[2] + s[2] / 2, p[3] + 2 * s[3], concrete = true})
	end
end
check(lights >= 10 and lights <= 18, "10 to 18 lights")
for i, zone in ipairs(ZONES) do check(markers[zone] == i, zone .. " has " .. i .. " marker cubes") end
local function floorAt(x, y) -- top of the platform there, nil over open air
	for _, p in ipairs(platforms) do
		if abs(x - p.x) <= 5 + 1e-6 and abs(y - p.y) <= 5 + 1e-6 then return p.z end
	end
end
check(floorAt(X, Y) == nil, "nothing in the middle: the zones are around it")

-- 0.3 m between every part and anything solid
local function distance(box, x, y, z)
	local dx = max(box[1] - x, 0, x - box[4])
	local dy = max(box[2] - y, 0, y - box[5])
	local dz = max(box[3] - z, 0, z - box[6])
	return sqrt(dx * dx + dy * dy + dz * dz)
end
for i, part in ipairs(parts) do
	for _, box in ipairs(blocks) do
		if distance(box, part.position[1], part.position[2], part.position[3]) < 40 then
			for _, p in ipairs(part.swept) do
				check(distance(box, p[1], p[2], p[3]) >= 0.3 - 1e-3, string.format("part %d comes within 0.3 m of an obstacle at %.1f %.1f", i, box[1], box[2]))
			end
		end
	end
end
-- the zones are islands: at least 8 m of open air between them
local function zoneOf(x, y) -- the part whose zone this is: the nearest one
	local best, which = math.huge, nil
	for i, part in ipairs(parts) do
		local d = (part.position[1] - x) ^ 2 + (part.position[2] - y) ^ 2
		if d < best then best, which = d, i end
	end
	return which
end
for _, a in ipairs(platforms) do
	for _, b in ipairs(platforms) do
		if zoneOf(a.x, a.y) ~= zoneOf(b.x, b.y) then
			check(max(abs(a.x - b.x), abs(a.y - b.y)) >= 10 + 8, "less than 8 m between two zones")
		end
	end
end

-- spawns: on fixed floor, 5 m apart, out of reach of every part, facing their zone, two per zone
local perZone = {}
local function carCorners(x, y, facing)
	local c, s, list = cos(facing), sin(facing), {}
	for _, d in ipairs({{2.25, 1}, {2.25, -1}, {-2.25, 1}, {-2.25, -1}}) do
		table.insert(list, {x + d[1] * c - d[2] * s, y + d[1] * s + d[2] * c})
	end
	return list
end
check(#arena.spawnLocations >= 12, "12 spawns or more")
for i, spawn in ipairs(arena.spawnLocations) do
	local facing = math.rad(90 - spawn.rz)
	for _, corner in ipairs(carCorners(spawn.x, spawn.y, facing)) do
		local top = floorAt(corner[1], corner[2])
		check(top and abs(spawn.z - 0.35 - top) < 0.01, "spawn " .. i .. " isn't all on fixed floor")
	end
	for j, part in ipairs(parts) do
		check(horizontalReach(part, spawn.x, spawn.y) >= CAR_REACH, "part " .. j .. " reaches spawn " .. i)
	end
	for j = 1, i - 1 do
		local other = arena.spawnLocations[j]
		check(sqrt((spawn.x - other.x) ^ 2 + (spawn.y - other.y) ^ 2) >= 5 - 1e-6, "spawns " .. j .. " and " .. i .. " are too close together")
	end
	local zone = zoneOf(spawn.x, spawn.y)
	perZone[zone] = (perZone[zone] or 0) + 1
	local part = parts[zone]
	local dx, dy = part.position[1] - spawn.x, part.position[2] - spawn.y
	check((dx * cos(facing) + dy * sin(facing)) / sqrt(dx * dx + dy * dy) > cos(math.rad(50)), "spawn " .. i .. " doesn't face its zone")
end
for i = 1, #parts do check((perZone[i] or 0) >= 2, "zone " .. i .. " has less than 2 spawns") end

-- goals: on fixed floor, not on a part, in every zone
check(#arena.goals >= 8, "8 goals or more")
local goalZones = {}
for i, goal in ipairs(arena.goals) do
	local top = floorAt(goal.x, goal.y)
	check(top and abs(goal.z - 0.15 - top) < 0.01, "goal " .. i .. " isn't on fixed floor")
	for j, part in ipairs(parts) do
		if part.type ~= "arm" then check(horizontalReach(part, goal.x, goal.y) >= 2, "goal " .. i .. " is on part " .. j) end
	end
	goalZones[zoneOf(goal.x, goal.y)] = true
end
for i = 1, #parts do check(goalZones[i], "zone " .. i .. " has no goal") end

-- speeds: platforms that carry cars at most 1.6 m/s and 2.5 m/s2, things that hit at most about 10 m/s
local function farthest(part, measure)
	local best = 0
	for _, p in pairs(part.prop.nodes) do best = max(best, measure(p)) end
	return best
end
local CARRIES = {lift = true, slide = true, turntable = true}
for i, part in ipairs(parts) do
	local radius = 1 -- m per unit of the part's speed, at its fastest point
	if path.TURNS[part.type] then radius = farthest(part, function(p) return sqrt(p[1] ^ 2 + p[2] ^ 2) end)
	elseif part.type == "swing" then radius = farthest(part, function(p) return sqrt(p[2] ^ 2 + p[3] ^ 2) end) end
	local carries = CARRIES[part.type] or part.model == "sumo_testbed_seesaw"
	local dt, last, top, hardest = 0.01, nil, 0, 0
	for k = 1, 30000 do
		local t = k * dt
		local _, speed = path.at(part, t)
		local v = abs(speed) * radius
		top = max(top, v)
		if last then
			local turning = (path.TURNS[part.type] or part.type == "swing") and speed * speed * radius or 0 -- towards the middle
			hardest = max(hardest, sqrt(((v - last) / dt) ^ 2 + turning ^ 2))
		elseif carries then
			check(v <= 0.25, "part " .. i .. " starts with a jolt of " .. v .. " m/s")
		end
		last = v
	end
	if carries then
		check(top <= 1.6, string.format("part %d carries cars at %.2f m/s", i, top))
		check(hardest <= 2.5, string.format("part %d carries cars at %.2f m/s2", i, hardest))
	else
		check(top <= 10.5, string.format("part %d hits at %.2f m/s", i, top))
	end
	part.top = top
end

-- "reach": the referee leaves cars alone that are this close to a part, so it covers the part but not much more
for i, part in ipairs(parts) do
	if part.model then
		local farthestNode = farthest(part, function(p) return sqrt(p[1] ^ 2 + p[2] ^ 2 + p[3] ^ 2) end)
		local reach = assert(raw.parts[i].reach, "part " .. i .. " has no reach")
		check(reach >= farthestNode - 0.3 and reach <= farthestNode + 2, string.format("part %d reaches %.2f m, not %g", i, farthestNode, reach))
	end
end
check(raw.parts[5].reach > parts[5].position[3] - FLOOR + 0.5, "the hammer's reach includes the cars under it")

-- the hammer passes 0.4 m above the floor, and nothing on the floor is near it
local hammer = parts[5]
local floorUnderHammer = assert(floorAt(hammer.position[1], hammer.position[2]), "floor under the hammer")
for k = -400, 400 do
	local state = math.rad(hammer.angle) * k / 400
	for _, p in pairs(hammer.prop.nodes) do
		local _, _, z = place(hammer, state, p)
		check(z - floorUnderHammer >= 0.4 - 1e-6, "the hammer comes closer than 0.4 m to the floor")
	end
end
for _, box in ipairs(blocks) do
	if box.concrete and box[3] < floorUnderHammer + 2 and floorAt((box[1] + box[4]) / 2, (box[2] + box[5]) / 2) then
		for _, p in ipairs(hammer.swept) do
			check(max(box[1] - p[1], 0, p[1] - box[4]) ^ 2 + max(box[2] - p[2], 0, p[2] - box[5]) ^ 2 >= CAR_REACH ^ 2, "something stands on the floor beside the hammer")
		end
	end
end

-- the spots file of the in-game test
local EXPECT = {arm = "knocked", lift = "lifted", slide = "carried", turntable = "turned", sumo_testbed_hammer = "knocked", sumo_testbed_seesaw = "tilted"}
check(type(spots) == "table" and #spots == #parts, "one spot per part")
local seen = {}
local function heightOver(part, state, x, y) -- of the part's top there, nil if it isn't over its top
	local mx, my, mz = unplace(part, state, x, y, part.position[3])
	-- the top is the plane z = 0 of the model: go along the world's vertical until we reach it
	local _, _, dz = unplace(part, state, x, y, part.position[3] + 1)
	local up = -mz / (dz - mz) -- m above the part's position
	mx, my, mz = unplace(part, state, x, y, part.position[3] + up)
	local prop = part.prop
	local inside
	if part.type == "turntable" then
		inside = sqrt(mx * mx + my * my) <= farthest(part, function(p) return sqrt(p[1] ^ 2 + p[2] ^ 2) end) * cos(pi / 12) + 1e-6
	else
		local hx = farthest(part, function(p) return abs(p[1]) end)
		local hy = farthest(part, function(p) return abs(p[2]) end)
		inside = abs(mx) <= hx + 1e-6 and abs(my) <= hy + 1e-6
	end
	return inside and part.position[3] + up or nil
end
for k, spot in ipairs(spots) do
	local i, p = spot.part, spot.position
	check(type(i) == "number" and parts[i] and not seen[i], "spot " .. k .. " has no part, or the same as another")
	seen[i] = true
	check(type(p) == "table" and #p == 3 and type(spot.heading) == "number" and type(spot.amount) == "number" and spot.amount > 0, "spot " .. k .. " is incomplete")
	local part = parts[i]
	check(spot.expect == (EXPECT[part.model] or EXPECT[part.type]), "spot " .. k .. " expects the wrong thing")
	local start = path.at(part, nil)
	local facing = math.rad(spot.heading)
	if part.type == "arm" or part.model == "sumo_testbed_hammer" then -- on the floor where it comes past
		check(abs(p[3] - 0.5 - assert(floorAt(p[1], p[2]), "spot " .. k .. " isn't over the floor")) < 0.01, "spot " .. k .. " is at the wrong height")
		for _, corner in ipairs(carCorners(p[1], p[2], facing)) do check(floorAt(corner[1], corner[2]), "spot " .. k .. " sticks out over the edge") end
	else -- on the part's top
		for _, corner in ipairs(carCorners(p[1], p[2], facing)) do
			check(heightOver(part, start, corner[1], corner[2]), "the car of spot " .. k .. " sticks out over its part")
		end
		check(abs(p[3] - 0.5 - heightOver(part, start, p[1], p[2])) < 0.01, "spot " .. k .. " isn't 0.5 m above its part")
	end
	-- what happens to it within 40 s of GO
	if part.type == "arm" then
		local dx, dy = p[1] - part.position[1], p[2] - part.position[2]
		local r = sqrt(dx * dx + dy * dy)
		check(r >= 4 and r <= path.ARM_TO - 3, "spot " .. k .. " isn't in the arm's reach")
		local ahead = path.turn(start + path.bend(r), math.atan2(dy, dx)) -- how far the car is ahead of the arm there
		check(ahead > math.rad(25), "spot " .. k .. " is too close to the arm: it would be hit before GO")
		local t = 0
		while path.arm(part, t) - start < ahead do t = t + 0.05 end
		check(t <= 10, "the arm reaches spot " .. k .. " after " .. t .. " s")
	elseif part.model == "sumo_testbed_hammer" then
		local mx, my = unplace(part, 0, p[1], p[2], part.position[3]) -- hanging straight down
		local hx = farthest(part, function(q) return abs(q[1]) end)
		check(abs(mx) <= hx and abs(my) < 0.5, "spot " .. k .. " isn't where the hammer passes the bottom")
		check(abs(start) > math.rad(30), "the hammer starts too close to the car of spot " .. k)
		local passes = false
		for t = 0, 40, 0.05 do if path.at(part, t) * start <= 0 then passes = true end end
		check(passes, "the hammer doesn't pass spot " .. k .. " within 40 s")
	else
		local low, high = math.huge, -math.huge -- how far it gets moved
		local angle = 0
		for t = 0, 40, 0.05 do
			local state = path.at(part, t)
			if part.type == "turntable" then angle = max(angle, abs(state - start))
			elseif part.type == "swing" then
				local mx, my = unplace(part, start, p[1], p[2], p[3] - 0.5)
				local _, _, z = place(part, state, {mx, my, 0})
				low, high = min(low, z), max(high, z)
			else low, high = min(low, state), max(high, state) end
		end
		if part.type == "turntable" then
			check(math.deg(angle) >= spot.amount, "the turntable doesn't turn spot " .. k .. " far enough")
			check(spot.amount >= 20, "a turn of at least 20 degrees")
		else
			check(high - low >= spot.amount * 1.2, "part " .. i .. " doesn't move the car of spot " .. k .. " far enough within 40 s")
		end
		if part.type == "lift" then check(abs(spot.amount - 0.7 * part.travel) < 0.01, "lifted: 0.7 x travel") end
		if part.type == "slide" then check(abs(spot.amount - 0.6 * part.travel) < 0.01, "carried: 0.6 x travel") end
	end
end

print(string.format("movertestbed_test: ok, %d checks", checks))
for i, part in ipairs(parts) do print(string.format("  part %d %-9s %-24s fastest %.2f m/s", i, part.type, part.model or MODELS[part.type], part.top)) end
