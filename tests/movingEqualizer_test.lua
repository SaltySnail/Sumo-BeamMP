-- Checks the arena Equalizer. Run from the repository root with Neovim: nvim -l tests/movingEqualizer_test.lua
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
local abs, min, max, sqrt = math.abs, math.min, math.max, math.sqrt
local folder = "Server/Sumo/Data/arenas/Equalizer/"
local arena = assert(vim.json.decode(read((os.getenv("SUMO_DATA") or "Server/Sumo/Data") .. "/arenas.json")).Equalizer, "missing from arenas.json")
local parts = assert(SumoMovers.check(vim.json.decode(read(folder .. "moving.json"))))
assert(#parts == 6 and #arena.goals == 9 and #arena.spawnLocations == 16)

-- the solid obstacles as boxes {x1, x2, y1, y2, bottom, top}, relative to the middle
local SIZES = { -- of the models, in m
	ind_platform_10x10 = {-5.007, 4.947, -4.977, 4.977, -22.13, 0.0738},
	buildingblock_concrete = {-2, 2, -0.5, 0.5, 0, 2},
}
local function hall(x, y, z) return x >= -246 and x <= 30 and y >= 78 and y <= 400 and z >= 400 and z <= 526 end
local objects, solids, platforms, lights = {}, {}, {}, 0
for line in read(folder .. "obstacles.prefab.json"):gmatch("[^\n]+") do
	local object = vim.json.decode(line)
	table.insert(objects, object)
	if object.class == "PointLight" then
		lights = lights + 1
		assert(hall(unpack(object.position)), "light outside the hall")
	end
	if object.shapeName then
		io.close(assert(io.open("Client" .. object.shapeName), object.shapeName))
		local size = assert(SIZES[object.shapeName:match("([%w_]+)%.dae")], object.shapeName)
		local m, p, s = object.rotationMatrix, object.position, object.scale
		local box = {math.huge, -math.huge, math.huge, -math.huge, math.huge, -math.huge}
		for corner = 0, 7 do
			local v = {size[1 + corner % 2] * s[1], size[3 + math.floor(corner / 2) % 2] * s[2], size[5 + math.floor(corner / 4)] * s[3]}
			local w = {}
			for k = 1, 3 do w[k] = p[k] + v[1] * m[k] + v[2] * m[3 + k] + v[3] * m[6 + k] end
			assert(hall(unpack(w)), object.shapeName .. " sticks out of the hall")
			for k, middle in ipairs({X, Y, FLOOR}) do
				box[2 * k - 1], box[2 * k] = min(box[2 * k - 1], w[k] - middle), max(box[2 * k], w[k] - middle)
			end
		end
		if object.collisionType ~= "None" then table.insert(solids, box) end
		if object.shapeName:find("ind_platform") then table.insert(platforms, box) end
	end
end
assert(#platforms == 12 + 8 and lights >= 10 and lights <= 18)
local function floorAt(x, y) -- height of the platform there, nil over an opening
	for _, p in ipairs(platforms) do
		if x >= p[1] - 0.06 and x <= p[2] + 0.06 and y >= p[3] - 0.06 and y <= p[4] + 0.06 then return p[6] end
	end
end

-- the ends of the ramps meet the floors
local ramps = 0
for _, object in ipairs(objects) do
	local m, p, scale = object.rotationMatrix, object.position, object.scale
	if m and abs(m[3]) > 0.01 then
		ramps = ramps + 1
		for side = -1, 1, 2 do
			local along, up = side * 2 * scale[1], 2 * scale[3]
			local x, z = p[1] - X + along * m[1] + up * m[7], p[3] - FLOOR + along * m[3] + up * m[9]
			local floor = assert(floorAt(x + side * 0.2, p[2] - Y), "a ramp ends over an opening")
			assert(abs(floor - z) < 0.02 and abs(x) > 9.9 and abs(x) < 32.9, "a ramp doesn't meet its floor")
		end
	end
end
assert(ramps == 4)

-- the bars: their size comes from the props
local bars, cycle = {}, 0
for i, part in ipairs(parts) do
	local model = part.model
	local prop = vim.json.decode(read("Client/vehicles/" .. model .. "/" .. model .. ".jbeam"))[model]
	for _, name in ipairs({model .. ".dae", "base.pc", "info.json", "main.materials.json"}) do read("Client/vehicles/" .. model .. "/" .. name) end
	local box, group, count = {math.huge, -math.huge, math.huge, -math.huge, math.huge, -math.huge}, "", 0
	for _, node in ipairs(prop.nodes) do
		if node.group then group = node.group end
		if node[1] and group == "mover" then
			count = count + 1
			for k = 1, 3 do box[2 * k - 1], box[2 * k] = min(box[2 * k - 1], node[k + 1]), max(box[2 * k], node[k + 1]) end
		end
	end
	assert(count > 0 and count <= 60 and box[6] == 0, model)
	assert(part.type == "lift" and part.wait == parts[1].wait and part.move == parts[1].move)
	cycle = 2 * (part.wait + part.move)
	assert(part.travel / 2 * math.pi / part.move <= 1.6 and part.travel / 2 * (math.pi / part.move) ^ 2 <= 2.5, "too fast for cars")
	bars[i] = {part = part, box = box, x = part.position[1] - X, y = part.position[2] - Y, z = part.position[3] - FLOOR}
end
local function top(bar, t) return bar.z + path.lift(bar.part, t) end
local function boxOf(bar, t)
	local b, z = bar.box, top(bar, t)
	return {bar.x + b[1], bar.x + b[2], bar.y + b[3], bar.y + b[4], z + b[5], z}
end
local function distance(a, b) -- between two boxes
	local sum = 0
	for k = 1, 5, 2 do sum = sum + max(0, a[k] - b[k + 1], b[k] - a[k + 1]) ^ 2 end
	return sqrt(sum)
end
local closest = math.huge
for t = 0, 2 * cycle, 0.05 do
	for i, bar in ipairs(bars) do
		local box = boxOf(bar, t)
		assert(hall(box[1] + X, box[3] + Y, box[5] + FLOOR) and hall(box[2] + X, box[4] + Y, box[6] + FLOOR))
		for _, solid in ipairs(solids) do closest = min(closest, distance(box, solid)) end
		for j = 1, i - 1 do
			local other = boxOf(bars[j], t)
			closest = min(closest, distance(box, other))
			if j == i - 1 and i ~= 4 then assert(box[5] < other[6] - 1 and other[5] < box[6] - 1, "a car can get under a bar") end
		end
	end
end
assert(closest > 0.29, "something touches: " .. closest) -- the platforms stick out 6 mm

-- Where a bar ends at a floor there is a wall under that floor, from its top to below the bar's lowest top
for _, i in ipairs({1, 3, 4, 6}) do
	local bar, side = bars[i], (i == 1 or i == 4) and -1 or 1
	local x, found = bar.x + side * (bar.box[2] + 0.5), false
	local floor = assert(floorAt(x, 0))
	for _, s in ipairs(solids) do
		if x > s[1] and x < s[2] and s[3] <= -10 + 0.01 and s[4] >= 10 - 0.01 and s[5] <= bar.z - 1 and floor - s[6] < 0.03 and floor >= s[6] then found = true end
	end
	assert(found, "no wall at bar " .. i)
end
-- and nothing hangs above a bar or closer than 2 m to its open sides
for _, bar in ipairs(bars) do
	for _, s in ipairs(solids) do
		local overlapsX = s[1] < bar.x + bar.box[2] and s[2] > bar.x + bar.box[1]
		assert(not overlapsX or s[3] > bar.y + bar.box[4] + 2 or s[4] < bar.y + bar.box[3] - 2, "a bar can crush a car against something")
	end
end

local boxes = SumoReferee.bounds(objects, arena.goals)
local function out(x, y, z) return SumoReferee.isOutOfBounds(boxes, {x = X + x, y = Y + y, z = FLOOR + z}) end
for x = -60, 60, 5 do
	for y = -45, 45, 5 do assert(out(x, y, -17) and out(x, y, -300) and not out(x, y, -3) and not out(x, y, 30)) end
end
for _, bar in ipairs(bars) do assert(not out(bar.x, bar.y, bar.z + bar.box[5] - 5), "a bar is in the out of bounds box") end

for i, goal in ipairs(arena.goals) do
	local x, y, z = goal.x - X, goal.y - Y, goal.z - FLOOR
	assert(abs(z - 0.15 - assert(floorAt(x, y), "goal over an opening")) < 0.01, "goal " .. i .. " isn't on its platform")
end
for i, spawn in ipairs(arena.spawnLocations) do
	local x, y, z = spawn.x - X, spawn.y - Y, spawn.z - FLOOR
	assert(abs(z - 0.35 - assert(floorAt(x, y), "spawn over an opening")) < 0.01, "spawn " .. i)
	for _, bar in ipairs(bars) do
		local dx, dy = max(0, abs(x - bar.x) - bar.box[2]), max(0, abs(y - bar.y) - bar.box[4])
		assert(sqrt(dx * dx + dy * dy) > 4, "a bar reaches spawn " .. i)
	end
	for j = 1, i - 1 do
		local other = arena.spawnLocations[j]
		assert(sqrt((spawn.x - other.x) ^ 2 + (spawn.y - other.y) ^ 2) >= 5, "spawns too close together")
	end
end

-- How long the bars take, at every moment of the cycle a car can arrive. A car drives on to the next bar when that is at most
-- STEP_UP higher and DROP lower during the CROSS s it is on both, and needs PER_BAR s from one edge to the next.
local STEP_UP, DROP, CROSS, PER_BAR = 0.1, 0.6, 0.6, 2
local function fixed(height) return function() return height end end
local row = {[0] = fixed(0)}
for i = 1, 3 do row[i] = function(t) return top(bars[i], t) end end
row[4] = fixed(2)
for i = 4, 6 do row[i + 1] = function(t) return top(bars[i], t) end end
row[8] = fixed(4)
local function crossing(from, to) -- worst time from one floor to the other
	local step, worst = from < to and 1 or -1, 0
	for start = 0, cycle, 0.1 do
		local t = start
		for i = from, to - step, step do
			if i ~= from then t = t + PER_BAR end
			local waited, fits = 0, false
			while not fits do
				fits = true
				for u = 0, CROSS, 0.1 do
					local up = row[i + step](t + u) - row[i](t + u)
					if up > STEP_UP or up < -DROP then fits = false break end
				end
				if not fits then t, waited = t + 0.1, waited + 0.1 end
				assert(waited <= cycle, "never gets from " .. i .. " to " .. i + step)
			end
			t = t + CROSS
		end
		worst = max(worst, t - start)
	end
	return worst
end
local SPEED, START = 8, 3 -- m/s on average over fixed floor, and s to turn and get going
local westUp, eastUp, westDown, eastDown = crossing(0, 4), crossing(4, 8), crossing(4, 0), crossing(8, 4)
local around = 27.8 + 2 * 37.8 + 27.8 -- m, middle of one deck to the middle of the other over a road
local half = 37.8 + 27.8 -- m, middle of a pad to the middle of a deck
local results = {
	{"west deck to island", START + 28 / SPEED + westUp}, {"east deck to island", START + 28 / SPEED + eastDown},
	{"pad to island", START + half / SPEED + min(westUp, eastDown)},
	{"island to a deck", START + 28 / SPEED + max(westDown, eastUp)},
	{"island to a pad", START + half / SPEED + min(westDown, eastUp)},
	{"deck to deck over a road", START + around / SPEED},
}
print(string.format("bars: %.1f s west to island, %.1f s back, %.1f s island to east, %.1f s back (worst cases)", westUp, westDown, eastUp, eastDown))
for _, result in ipairs(results) do
	print(string.format("%s: %.1f s", result[1], result[2]))
	assert(result[2] <= arena.safezoneTime - 5, result[1] .. " takes too long")
end
print(string.format("movingEqualizer_test: ok, closest %.3f m", closest))
