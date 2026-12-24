-- Simulates cars that cross a gap of AsteroidBelt with Client/lua/vehicle/extensions/auto/SumoFloat.lua: without help a car
-- that dips its nose over the edge ends up under the next asteroid, with help it lands on it.
-- Run from the repository root with LuaJIT (what the game uses), for example with Neovim:
--   nvim -l tests/floatGuide_test.lua
local GAP, HALF, GRAVITY = 45, 15, 9.81 -- the asteroids are 30 m wide and long

local car -- position, velocity (x across the gap, y sideways, z up), tilt: how far the nose points down (radians)
local function vec(x, y, z) return {x = x, y = y, z = z} end
v = {data = {refNodes = {[0] = {ref = 1}}, nodes = {[1] = {pos = vec(0, 0, 0.5)}, [2] = {pos = vec(1, 1, 0.1)}, [3] = {pos = vec(1, 1, 1.5)}}}}
obj = {
	getPositionXYZ = function() return car.p.x, car.p.y, car.p.z end,
	getVelocityXYZ = function() return car.v.x, car.v.y, car.v.z end,
	getDirectionVectorXYZ = function() return math.cos(car.tilt) * car.facing, 0, -math.sin(car.tilt) end,
	getDirectionVectorUpXYZ = function() return math.sin(car.tilt) * car.facing, 0, math.cos(car.tilt) end,
}
local hardest = 0
velocityVE = {addAngularVelocity = function(x, y, z, _, roll)
	hardest = math.max(hardest, math.sqrt(x * x + y * y + z * z) / car.dt)
	car.v = vec(car.v.x + x, car.v.y + y, car.v.z + z)
	car.spin = car.spin - roll * car.facing -- turning around +y points a nose that faces +x down
end}
local loaded, Float = pcall(dofile, "Client/lua/vehicle/extensions/auto/SumoFloat.lua")
if not loaded then Float = {setGuide = function() end, updateGFX = function() end} end

-- Drives off the edge at x = 0. Returns nil when the car stops on the other island, or what went wrong
local function cross(start, guided)
	car = {p = vec(start.x or 0, start.y or 0, 0.4 + (start.h or 0)), v = vec(start.vx, start.vy or 0, start.vz or 0),
		tilt = start.tilt or 0, spin = start.spin or 0, facing = start.facing or 1, dt = start.dt or 1 / 60}
	Float.setGuide()
	if guided then Float.setGuide(0, 0, GAP, 0, 0) end
	local far
	for _ = 1, 40 / car.dt do
		local dt, x = car.dt, car.p.x
		local over = x > 0 and x < GAP -- over the gap, elsewhere there is ground
		if over then
			Float.updateGFX(dt)
		elseif car.p.z > 0.4 then
			car.v.z = car.v.z - GRAVITY * dt
		else -- on the ground: brakes
			local speed = math.sqrt(car.v.x ^ 2 + car.v.y ^ 2)
			local less = math.max(0, speed - 7 * dt) / math.max(speed, 0.01)
			car.v = vec(car.v.x * less, car.v.y * less, 0)
			car.p.z = 0.4
			if speed < 0.1 then return nil, car.p.x > GAP / 2 end
		end
		car.p = vec(car.p.x + car.v.x * dt, car.p.y + car.v.y * dt, car.p.z + car.v.z * dt)
		car.tilt = car.tilt + car.spin * dt
		if over and not (car.p.x > 0 and car.p.x < GAP) then
			far = true
			if car.p.z - 0.4 < 0.15 then return ("hits the side of the island %.1f m too low"):format(0.4 - car.p.z) end
			if math.abs(car.tilt) > 0.5 then return ("arrives %.0f degrees tilted"):format(math.deg(car.tilt)) end
		end
		if far and math.abs(car.p.y) > HALF - 1 then return ("misses the island sideways, %.1f m off"):format(car.p.y) end
		if car.p.x > GAP + 2 * HALF - 1 or car.p.x < -2 * HALF + 1 then return "shoots over the island" end
		if car.p.z < -16 then return "falls" end
	end
	return "never arrives"
end

assert(cross({vx = 20, vz = -2, spin = 0.3}), "a car that dips over the edge should fail without help, that is what players ran into")
assert(loaded, "SumoFloat.lua is missing: " .. tostring(Float))

local count = 0
local function expect(start, what)
	local problem, crossed = cross(start, true)
	count = count + 1
	if problem or not crossed then
		error(("%s: %s (%s)"):format(what, problem or "came back", vim and vim.inspect(start):gsub("%s+", " ") or ""), 2)
	end
end
for kmh = 10, 130, 10 do
	for _, vz in ipairs({-5, -2, 0, 3}) do
		for _, y in ipairs({-11, 0, 11}) do
			for _, aim in ipairs({-9, 0, 9}) do -- the point of the other island the car drives at
				for _, dt in ipairs({1 / 25, 1 / 60, 1 / 144}) do
					local vx = kmh / 3.6 + 6 -- with the boost
					expect({vx = vx, vy = (aim - y) / GAP * vx, vz = vz, y = y, spin = 0.5, tilt = 0.1, dt = dt}, kmh .. " km/h")
				end
			end
		end
	end
end
expect({x = 1, vx = 0}, "standing still over the gap")
expect({x = 20, h = -6, vx = 15, vz = -3}, "already far below the island")
expect({x = 28, h = -4, vx = 20, vz = -1}, "late rescue")
expect({x = 20, vx = 12, vy = 5, y = 12}, "bumped sideways")
expect({x = 10, vx = 10, tilt = 2.8}, "upside down")
expect({vx = 12, facing = -1}, "backwards")

car = {p = vec(20, 0, 0), v = vec(-10, 0, 0), tilt = 0, spin = 0, facing = 1, dt = 1 / 60}
Float.setGuide(0, 0, GAP, 0, 0)
for _ = 1, 60 do Float.updateGFX(car.dt) end
assert(car.v.x < -8, "a car that goes the other way is helped the other way")
local before = car.v
Float.setGuide()
Float.updateGFX(car.dt)
assert(car.v == before, "no help without a guide")
assert(hardest < 45, "a push of " .. hardest .. " m/s2 is too rough")
print("floatGuide_test: ok, " .. count .. " crossings")
