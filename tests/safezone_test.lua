-- Tests for boxTouchesSafezone in Client/lua/ge/extensions/Sumo.lua. Run from the repository root with any Lua 5.3 interpreter:
--   lua tests/safezone_test.lua
local V = {}
V.__index = V
function vec3(x, y, z)
	if type(x) == "table" then x, y, z = x.x, x.y, x.z end
	return setmetatable({x = x, y = y, z = z}, V)
end
V.__add = function(a, b) return vec3(a.x + b.x, a.y + b.y, a.z + b.z) end
V.__sub = function(a, b) return vec3(a.x - b.x, a.y - b.y, a.z - b.z) end
V.__mul = function(a, s) return vec3(a.x * s, a.y * s, a.z * s) end
function V:dot(b) return self.x * b.x + self.y * b.y + self.z * b.z end

-- the function is local to the extension, which only loads inside the game, so take it from the source
local file = assert(io.open("Client/lua/ge/extensions/Sumo.lua", "r"))
local source = file:read("a"):gsub("\r\n", "\n")
file:close()
assert(load(source, "Sumo.lua")) -- the whole extension still compiles
local touches = load(assert(source:match("local (function boxTouchesSafezone.-\nend)\n")) .. "\nreturn boxTouchesSafezone")()

local function car(yaw, roll) -- half axes of a 2 x 4.6 x 1.4 m car
	local right = vec3(math.cos(yaw) * math.cos(roll), math.sin(yaw) * math.cos(roll), -math.sin(roll))
	local forward = vec3(-math.sin(yaw), math.cos(yaw), 0)
	local up = vec3(math.cos(yaw) * math.sin(roll), math.sin(yaw) * math.sin(roll), math.cos(roll))
	return {right * 1, forward * 2.3, up * 0.7}
end
local function zone(r, h) return vec3(r, 0, 0), vec3(0, r, 0), vec3(0, 0, h) end
local goal = vec3(100, -50, 20)
local function at(x, y, z, yaw, r, h) return touches(goal + vec3(x, y, z), car(yaw, 0), goal, zone(r, h)) end

assert(at(0, 0, 0.7, 0, 6.6, 6.6), "in the middle")
assert(at(7.5, 0, 0.7, 0, 6.6, 6.6), "one side in")
assert(not at(7.7, 0, 0.7, 0, 6.6, 6.6), "just next to it")
assert(at(0, 8.8, 0.7, 0, 6.6, 6.6), "nose in")
assert(not at(0, 9, 0.7, 0, 6.6, 6.6), "nose just outside")
assert(not at(7, 8, 0.7, 0, 6.6, 6.6), "the corners of the old square are outside")

-- random cars around full size, small and stretched safezones, compared with sampling the whole box
math.randomseed(1)
local checked = {[true] = 0, [false] = 0}
for _ = 1, 200 do
	local r = ({6.6, 3.2, 1.6, 0.8})[math.random(4)]
	local h = math.max(r, 2.5)
	local axes = car(math.random() * 6.28, math.random() * 6.28)
	local offset = vec3((math.random() * 2 - 1) * (r + 3), (math.random() * 2 - 1) * (r + 3), math.random() * (h + 1))
	local nearest, n = math.huge, 8
	for i = -n, n do for j = -n, n do for k = -n, n do
		local p = offset + axes[1] * (i / n) + axes[2] * (j / n) + axes[3] * (k / n)
		nearest = math.min(nearest, (p.x / r) ^ 2 + (p.y / r) ^ 2 + (p.z / h) ^ 2)
	end end end
	local got = touches(goal + offset, axes, goal, zone(r, h))
	if nearest <= 1 then
		assert(got, "sampling found a point inside")
		checked[true] = checked[true] + 1
	elseif nearest > 1.6 then -- closer than this the sampling is too coarse to tell
		assert(not got, "sampling found no point inside")
		checked[false] = checked[false] + 1
	end
end
assert(checked[true] > 30 and checked[false] > 30, "both outcomes covered")
print("safezone tests passed")
