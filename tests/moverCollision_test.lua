-- Checks the collision of every moving part (Client/vehicles/sumo_*). Run from the repository root with Neovim:
-- nvim -l tests/moverCollision_test.lua
-- BeamNG wants the corners of a collision triangle counterclockwise seen from outside, so its normal points out of the part. A part
-- turned inside out pulls cars in. And the nodes of a surface a tyre stands on must not collide themselves: a tyre sinks into it a
-- little and catches on them, then pops (tools/carousel/build_parts.py: loose).
local STEEP = 0.5 -- the z of the normal of the steepest surface a tyre stands on, as in build_parts.py
local EDGE = 0.02 -- m, rays closer than this to an edge of a triangle are left out: they may count it twice or not at all
local GRID = 0.37 -- m between the vertical rays, not a round number so they don't run along rows of nodes

local function read(name)
	local file = assert(io.open(name, "rb"), name .. " is missing")
	local text = file:read("*a")
	file:close()
	return text
end
local function cross(u, v) return {u[2] * v[3] - u[3] * v[2], u[3] * v[1] - u[1] * v[3], u[1] * v[2] - u[2] * v[1]} end
local function minus(a, b) return {a[1] - b[1], a[2] - b[2], a[3] - b[3]} end

local function check(model)
	local jbeam = vim.json.decode(read("Client/vehicles/" .. model .. "/" .. model .. ".jbeam"))[model]
	local nodes, collides, group, collision = {}, {}, "", true
	for i, row in ipairs(jbeam.nodes) do
		if i > 1 and row[1] == nil then
			if row.group ~= nil then group = row.group end
			if row.collision ~= nil then collision = row.collision end
		elseif i > 1 and group == "mover" then
			nodes[row[1]], collides[row[1]] = {row[2], row[3], row[4]}, collision
		end
	end
	local triangles, edges, open, volume = {}, {}, 0, 0
	for i, t in ipairs(jbeam.triangles) do
		if i > 1 and t[1] ~= nil then
			local a, b, c = nodes[t[1]], nodes[t[2]], nodes[t[3]]
			assert(a and b and c, model .. ": a triangle with a node that does not move")
			local n = cross(minus(b, a), minus(c, a))
			local length = math.sqrt(n[1] ^ 2 + n[2] ^ 2 + n[3] ^ 2)
			assert(length > 1e-6, model .. ": a triangle without area, " .. table.concat(t, " "))
			table.insert(triangles, {a, b, c, n = n, up = n[3] / length, names = t})
			volume = volume + (a[1] * (b[2] * c[3] - b[3] * c[2]) - a[2] * (b[1] * c[3] - b[3] * c[1]) + a[3] * (b[1] * c[2] - b[2] * c[1])) / 6
			for k = 1, 3 do
				local edge = t[k] .. " " .. t[k % 3 + 1]
				-- the same edge twice in the same direction: two triangles on top of each other, or a neighbour turned the other way
				assert(not edges[edge], model .. ": the edge " .. edge .. " is in two triangles that face the same way")
				edges[edge] = true
			end
		end
	end
	for edge in pairs(edges) do
		local from, to = edge:match("(%S+) (%S+)")
		if not edges[to .. " " .. from] then open = open + 1 end
	end
	assert(volume > 0, model .. " is inside out")

	-- straight down through the part: the first surface faces up and the last one down, and in between they take turns
	local low, high = {math.huge, math.huge}, {-math.huge, -math.huge}
	for _, p in pairs(nodes) do
		for k = 1, 2 do low[k], high[k] = math.min(low[k], p[k]), math.max(high[k], p[k]) end
	end
	local rays = 0
	for x = low[1] + GRID / 2, high[1], GRID do
		for y = low[2] + GRID / 2, high[2], GRID do
			local hits, unsure = {}, false
			for _, t in ipairs(triangles) do
				if math.abs(t.n[3]) > 1e-9 then
					-- barycentric coordinates of (x, y) in the triangle seen from above
					local a, b, c = t[1], t[2], t[3]
					local d = (b[2] - c[2]) * (a[1] - c[1]) + (c[1] - b[1]) * (a[2] - c[2])
					local u = ((b[2] - c[2]) * (x - c[1]) + (c[1] - b[1]) * (y - c[2])) / d
					local v = ((c[2] - a[2]) * (x - c[1]) + (a[1] - c[1]) * (y - c[2])) / d
					local w = 1 - u - v
					if u >= 0 and v >= 0 and w >= 0 then
						local span = math.sqrt((a[1] - b[1]) ^ 2 + (a[2] - b[2]) ^ 2) + math.sqrt((b[1] - c[1]) ^ 2 + (b[2] - c[2]) ^ 2)
						if math.min(u, v, w) * span < EDGE then unsure = true end
						table.insert(hits, {z = u * a[3] + v * b[3] + w * c[3], up = t.n[3] > 0, names = t.names})
					end
				end
			end
			if not unsure and #hits > 0 then
				rays = rays + 1
				table.sort(hits, function(p, q) return p.z > q.z end)
				local first = hits[1]
				assert(first.up, string.format("%s: the top at %.2f, %.2f faces down (%s)", model, x, y, table.concat(first.names, " ")))
				if open == 0 then
					-- a surface that faces up is a way in, one that faces down a way out; closed shapes may overlap
					local depth = 0
					for _, hit in ipairs(hits) do
						depth = depth + (hit.up and 1 or -1)
						assert(depth >= 0, string.format("%s: out of it more often than in at %.2f, %.2f, z %.2f (%s)",
							model, x, y, hit.z, table.concat(hit.names, " ")))
					end
					assert(depth == 0, string.format("%s: the bottom at %.2f, %.2f faces up", model, x, y))
				end
			end
		end
	end
	assert(rays > 0, model .. ": no ray went through it")

	local soft = 0
	for _, t in ipairs(triangles) do
		if t.up >= STEEP then
			for _, name in ipairs(t.names) do
				assert(not collides[name], model .. ": " .. name .. " is on a surface tyres stand on, but collides itself")
			end
		end
	end
	for _, c in pairs(collides) do if not c then soft = soft + 1 end end
	return #triangles, rays, soft
end

local models = {}
for _, file in ipairs(vim.fn.glob("Client/vehicles/sumo_*/*.jbeam", false, true)) do
	local folder, name = file:match("vehicles[/\\]([^/\\]+)[/\\]([^/\\]+)%.jbeam$")
	if folder == name then table.insert(models, name) end
end
table.sort(models)
assert(#models >= 20, "found only " .. #models .. " moving parts")
for _, model in ipairs(models) do
	local triangles, rays, soft = check(model)
	print(string.format("%-22s %4d triangles, %4d rays, %3d nodes that don't collide", model, triangles, rays, soft))
end

-- the turning floor of Carousel, where tyres popped: all of its top
local floor = vim.json.decode(read("Client/vehicles/sumo_fair_floor/sumo_fair_floor.jbeam")).sumo_fair_floor
local collision, top = true, 0
for i, row in ipairs(floor.nodes) do
	if i > 1 and row[1] == nil and row.collision ~= nil then collision = row.collision end
	if i > 1 and row[1] and row[1]:find("^n") and row[4] > -0.1 then
		top = top + 1
		assert(not collision, "a node on top of the merry-go-round floor collides")
	end
end
assert(top >= 148, "the merry-go-round floor has " .. top .. " nodes on top")
print("moverCollision: ok, " .. #models .. " moving parts")
