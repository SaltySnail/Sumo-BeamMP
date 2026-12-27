-- Checks the arena WreckingYard. Run from the repository root with Neovim: nvim -l tests/movingWreckingYard_test.lua
-- SUMO_DATA: another Data folder than Server/Sumo/Data
package.path = "Client/lua/common/?.lua;" .. package.path
local path = require("sumoMoverPath")
dofile("Server/Sumo/SumoReferee.lua")
dofile("Server/Sumo/SumoMovers.lua")
local abs, sqrt, sin, cos, min, max, huge = math.abs, math.sqrt, math.sin, math.cos, math.min, math.max, math.huge
local function read(name)
	local file = assert(io.open(name, "rb"), name .. " is missing")
	local text = file:read("*a")
	file:close()
	return text
end
local X, Y, FLOOR = -106.7, 230.6, 435 -- the middle
local data = os.getenv("SUMO_DATA") or "Server/Sumo/Data"
local folder = data .. "/arenas/WreckingYard/"
local arena = assert(vim.json.decode(read(data .. "/arenas.json")).WreckingYard, "missing from arenas.json")
local parts = assert(SumoMovers.check(vim.json.decode(read(folder .. "moving.json"))))
assert(#parts == 5 and #arena.goals == 12 and #arena.spawnLocations == 16)

-- everything that stands still, as boxes around the middle of the arena: {low x, high x, low y, high y, low z, high z}
local SIZES = { -- of the models: half x, half y, low z, high z
	ind_platform_10x10 = {5.01, 4.98, -22.2, 0.0738}, ind_platform_10x5 = {5.01, 2.49, -22.2, 0.0741},
	buildingblock_concrete = {2, 0.5, 0, 2}, s_containers_40_beamng = {1.24, 6.11, 0, 2.59},
}
local objects, boxes, floors, lights = {}, {}, {}, 0
local function inHall(x, y, z)
	return x > -246 and x < 30 and y > 78 and y < 400 and z > 400 and z < 526
end
for line in read(folder .. "obstacles.prefab.json"):gmatch("[^\n]+") do
	local object = vim.json.decode(line)
	table.insert(objects, object)
	if object.class == "PointLight" then
		lights = lights + 1
		assert(inHall(unpack(object.position)))
	end
	if object.shapeName then
		io.close(assert(io.open("Client" .. object.shapeName), object.shapeName))
		local kind = object.shapeName:match("([%w_]+)%.dae$")
		local size, p, s, m = assert(SIZES[kind], kind), object.position, object.scale, object.rotationMatrix
		local hx, hy = size[1] * s[1], size[2] * s[2]
		if abs(m[1]) < 0.001 then hx, hy = hy, hx else assert(abs(abs(m[1]) - 1) < 1e-6) end
		local x, y, z = p[1] - X, p[2] - Y, p[3] - FLOOR
		local box = {x - hx, x + hx, y - hy, y + hy, z + size[3] * s[3], z + size[4] * s[3], kind = kind}
		table.insert(boxes, box)
		if kind:find("platform") then
			assert(abs(box[6]) < 0.001)
			table.insert(floors, box)
		end
		for i = 1, 2 do assert(inHall(box[i] + X, box[i + 2] + Y, box[i + 4] + FLOOR), "outside the hall") end
	end
end
assert(#floors == 16 + 16 + 11 and lights >= 10 and lights <= 18)
local function inside(b, x, y, margin)
	return x >= b[1] - margin and x <= b[2] + margin and y >= b[3] - margin and y <= b[4] + margin
end
local function floorAt(x, y, bridges)
	for _, b in ipairs(floors) do if (bridges or b.kind == "ind_platform_10x10") and inside(b, x, y, 0.03) then return true end end
end
local function blocked(x, y, margin) -- by something that stands on the floor
	for _, b in ipairs(boxes) do if b[6] > 0.2 and b[5] < 2 and inside(b, x, y, margin) then return true end end
end

local out = SumoReferee.bounds(objects, arena.goals)
local function isOut(x, y, z) return SumoReferee.isOutOfBounds(out, {x = X + x, y = Y + y, z = FLOOR + z}) end
for x = -60, 60, 5 do
	for y = -50, 50, 5 do assert(not isOut(x, y, 0.3) and not isOut(x, y, -5) and isOut(x, y, -10) and isOut(x, y, -200)) end
end

-- every point of the hammer: the corners of its model and, for what a car feels, its nodes
local points, collide = {}, {}
local jbeam = vim.json.decode(read("Client/vehicles/sumo_wreck_hammer/sumo_wreck_hammer.jbeam")).sumo_wreck_hammer
local dae = read("Client/vehicles/sumo_wreck_hammer/sumo_wreck_hammer.dae")
local numbers = {}
for n in dae:match('<float_array id="p%-a"[^>]*>([^<]*)<'):gmatch("%S+") do table.insert(numbers, tonumber(n)) end
for i = 1, #numbers, 3 do table.insert(points, {numbers[i], numbers[i + 1], numbers[i + 2]}) end
local byName, fixed = {}, nil
for i, row in ipairs(jbeam.nodes) do
	if row.fixed ~= nil then fixed = row.fixed end
	if i > 1 and #row == 4 and not fixed then
		byName[row[1]] = {row[2], row[3], row[4]}
		table.insert(collide, byName[row[1]])
		table.insert(points, byName[row[1]])
	end
end
assert(#collide > 20 and #collide <= 60)
-- closed and turned the right way round: every edge is used once in each direction, and the volume is positive
local edges, volume = {}, 0
for i, t in ipairs(jbeam.triangles) do
	if i > 1 and #t == 3 then
		for k = 1, 3 do
			local edge = t[k] .. " " .. t[k % 3 + 1]
			assert(not edges[edge], "edge used twice")
			edges[edge] = true
		end
		local a, b, c = byName[t[1]], byName[t[2]], byName[t[3]]
		volume = volume + (a[1] * (b[2] * c[3] - b[3] * c[2]) + a[2] * (b[3] * c[1] - b[1] * c[3]) + a[3] * (b[1] * c[2] - b[2] * c[1])) / 6
	end
end
for edge in pairs(edges) do
	local a, b = edge:match("(%S+) (%S+)")
	assert(edges[b .. " " .. a], "a hole in the hammer")
end
assert(volume > 10 and volume < 16, volume)

local function place(part, angle, p) -- the same as in sumoMover.lua, from the middle of the arena
	local h = math.rad(part.heading)
	local y, z = p[2] * cos(angle) - p[3] * sin(angle), p[2] * sin(angle) + p[3] * cos(angle)
	return part.position[1] - X + p[1] * cos(h) - y * sin(h), part.position[2] - Y + p[1] * sin(h) + y * cos(h), part.position[3] - FLOOR + z
end
local LOOK = 0.02 -- s between two samples
local reach, fastest, shortestFree, longestWait = {}, 0, huge, 0
for i, part in ipairs(parts) do
	assert(part.type == "swing" and part.model == "sumo_wreck_hammer")
	local all = {huge, -huge, huge, -huge, huge, -huge} -- the box around the whole swing
	local free, lastHit, firstHit, busy = 0, nil, nil, 0
	for t = 0, 2 * part.period, LOOK do
		local angle, speed = path.swing(part, t)
		local now = {huge, -huge, huge, -huge, huge, -huge}
		local low = false -- whether it is over the bridge, low enough for a car
		local side = {huge, -huge}
		for _, p in ipairs(points) do
			local x, y, z = place(part, angle, p)
			assert(inHall(x + X, y + Y, z + FLOOR))
			assert(z > 0.39, "too close to the floor")
			for k, value in ipairs({x, y, z}) do
				now[2 * k - 1], now[2 * k] = min(now[2 * k - 1], value), max(now[2 * k], value)
			end
			-- the head over its full height, which is on the safe side
			if p[3] < -9 then
				local v = part.heading == 0 and y - (part.position[2] - Y) or x - (part.position[1] - X)
				side[1], side[2] = min(side[1], v), max(side[2], v)
				fastest = max(fastest, abs(speed) * sqrt(p[2] ^ 2 + p[3] ^ 2))
			end
		end
		low = side[1] < 2.5 and side[2] > -2.5
		if low then
			if free > 0 and lastHit then shortestFree = min(shortestFree, free) end
			free, lastHit, busy = 0, t, busy + LOOK
			longestWait = max(longestWait, busy)
		else
			free, busy = free + LOOK, 0
		end
		for k = 1, 6 do all[k] = (k % 2 == 1 and min or max)(all[k], now[k]) end
		-- its own thin slab along the bridge moves, so compare against everything fixed with each piece of the hammer
		for _, b in ipairs(boxes) do
			local over = b.kind:find("platform") -- floors are below, checked by z above
			if not over then
				local apart = max(now[1] - b[2], b[1] - now[2], now[3] - b[4], b[3] - now[4], now[5] - b[6], b[5] - now[6])
				if apart < 0.3 then -- the boxes overlap: look at the hub and the arm near the axis apart from the head
					local near = {huge, -huge, huge, -huge, huge, -huge}
					local far = {huge, -huge, huge, -huge, huge, -huge}
					for _, p in ipairs(points) do
						local x, y, z = place(part, angle, p)
						local groups = p[3] > -2.8 and {near} or {far}
						if p[3] > -2.8 and p[3] < -2 then groups = {near, far} end
						for _, g in ipairs(groups) do
							for k, value in ipairs({x, y, z}) do g[2 * k - 1], g[2 * k] = min(g[2 * k - 1], value), max(g[2 * k], value) end
						end
					end
					for _, g in ipairs({near, far}) do
						local gap = max(g[1] - b[2], b[1] - g[2], g[3] - b[4], b[3] - g[4], g[5] - b[6], b[5] - g[6])
						assert(gap >= 0.299, string.format("hammer %d is %.3f m from a %s", i, gap, b.kind))
					end
				end
			end
		end
	end
	reach[i] = all
	for j = 1, i - 1 do -- whole swings, so whatever their phases are
		local o = reach[j]
		assert(max(all[1] - o[2], o[1] - all[2], all[3] - o[4], o[3] - all[4]) > 5, "two hammers can touch")
	end
	-- nothing next to it to crush a car against
	local x, y = part.position[1] - X, part.position[2] - Y
	assert(floorAt(x, y, true) and not floorAt(x, y))
	for v = -12, 12, 0.5 do
		for u = -5.6, 5.6, 0.7 do
			local px, py = x + u, y + v
			if part.heading == 90 then px, py = x + v, y + u end
			assert(not blocked(px, py, 0) and (abs(v) <= 2.5 or not floorAt(px, py, true)), "something beside hammer " .. i)
		end
	end
end
assert(fastest >= 6 and fastest <= 10, fastest)
assert(shortestFree >= 2, "no time to get past: " .. shortestFree)

for i, goal in ipairs(arena.goals) do
	local x, y = goal.x - X, goal.y - Y
	assert(floorAt(x, y) and abs(goal.z - FLOOR - 0.15) < 0.01 and not blocked(x, y, 2), "goal " .. i)
end
for i, spawn in ipairs(arena.spawnLocations) do
	local x, y = spawn.x - X, spawn.y - Y
	assert(abs(spawn.z - FLOOR - 0.35) < 0.01)
	local facing = math.rad(90 - spawn.rz)
	for u = -2.4, 2.4, 0.4 do -- the whole car stands free
		for v = -1.1, 1.1, 0.55 do
			local px, py = x + u * cos(facing) - v * sin(facing), y + u * sin(facing) + v * cos(facing)
			assert(floorAt(px, py) and not blocked(px, py, 0.3), "spawn " .. i)
		end
	end
	for _, r in ipairs(reach) do assert(max(r[1] - x, x - r[2], r[3] - y, y - r[4]) > 3, "a hammer can reach spawn " .. i) end
	for j = 1, i - 1 do
		local other = arena.spawnLocations[j]
		assert(sqrt((spawn.x - other.x) ^ 2 + (spawn.y - other.y) ^ 2) >= 5, "spawns too close together")
	end
end

-- How far it is by car from anywhere to every goal: a grid of 1 m, 1.2 m away from every edge and obstacle
local open, cells = {}, {}
local function key(x, y) return (x + 100) * 1000 + y + 100 end
for x = -50, 50 do
	for y = -36, 36 do
		local ok = not blocked(x, y, 1.2)
		for u = -1.2, 1.2, 1.2 do for v = -1.2, 1.2, 1.2 do ok = ok and floorAt(x + u, y + v, true) end end
		if ok then
			open[key(x, y)] = true
			table.insert(cells, {x, y})
		end
	end
end
-- cost in s. Every hammer on the way costs the longest wait and braking and starting again
local SPEED, STOP = 8, 3 -- m/s on average, s
local function hammerAt(x, y)
	for i, part in ipairs(parts) do
		if abs(x - part.position[1] + X) < 0.5 and abs(y - part.position[2] + Y) < 4 and part.heading == 0
			or abs(y - part.position[2] + Y) < 0.5 and abs(x - part.position[1] + X) < 4 and part.heading == 90 then return i end
	end
end
local worst, worstMeters = 0, 0
local STEPS = {{1, 0, 1}, {-1, 0, 1}, {0, 1, 1}, {0, -1, 1}, {1, 1, 1.4143}, {1, -1, 1.4143}, {-1, 1, 1.4143}, {-1, -1, 1.4143}}
for _, goal in ipairs(arena.goals) do
	local gx, gy = math.floor(goal.x - X + 0.5), math.floor(goal.y - Y + 0.5)
	local cost, queue, first, queued = {[key(gx, gy)] = 0}, {{gx, gy}}, 1, {}
	while queue[first] do
		local x, y = unpack(queue[first])
		first = first + 1
		queued[key(x, y)] = nil
		for _, s in ipairs(STEPS) do
			local k = key(x + s[1], y + s[2])
			if open[k] then
				local c = cost[key(x, y)] + s[3] / SPEED + (hammerAt(x + s[1], y + s[2]) and longestWait + STOP or 0)
				if c < (cost[k] or huge) - 1e-9 then
					cost[k] = c
					if not queued[k] then
						queued[k] = true
						table.insert(queue, {x + s[1], y + s[2]})
					end
				end
			end
		end
	end
	for _, cell in ipairs(cells) do
		local c = assert(cost[key(cell[1], cell[2])], "a goal can't be reached")
		worst = max(worst, c)
	end
end
assert(worst < arena.safezoneTime, "too far: " .. worst)

-- every platform has at least two bridges: with any one bridge gone everything is still connected
for gone = 1, #parts do
	local x, y = arena.goals[1].x - X, arena.goals[1].y - Y
	local seen, stack, count = {[key(math.floor(x + 0.5), math.floor(y + 0.5))] = true}, {{math.floor(x + 0.5), math.floor(y + 0.5)}}, 0
	while #stack > 0 do
		local cell = table.remove(stack)
		count = count + 1
		for s = 1, 4 do
			local nx, ny = cell[1] + STEPS[s][1], cell[2] + STEPS[s][2]
			if open[key(nx, ny)] and not seen[key(nx, ny)] and hammerAt(nx, ny) ~= gone then
				seen[key(nx, ny)] = true
				table.insert(stack, {nx, ny})
			end
		end
	end
	assert(count > #cells - 10, "one bridge is the only way")
end
print(string.format("movingWreckingYard_test: ok (head up to %.1f m/s, bridge free for %.2f s, blocked for %.2f s, worst way to a goal %.1f s of %d)",
	fastest, shortestFree, longestWait, worst, arena.safezoneTime))
