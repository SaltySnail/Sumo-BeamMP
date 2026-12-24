-- Helps the player's own car across a gap without gravity (AsteroidBelt): keeps it level and above the next island, bends its
-- course onto that island and slows it down enough to stop there. A car that sinks is lifted before it gets to the far side.
-- The game engine side turns it on and off, see gravityZones in lua/ge/extensions/Sumo.lua.
local M = {}

local HEIGHT = 1.1 -- m, lowest point of the car above the islands
local LAND_WITHIN = 8 -- m from the middle of the lane, the islands are 15 m to each side
local STOP_WITHIN = 12 -- m from the middle, where a car that still slides sideways has to stand still
local SLOWEST, FASTEST, ARRIVAL = 9, 26, 14 -- m/s along the gap: at least, at most, and at most at the far side
local PUSH_ALONG, PUSH_ASIDE, PUSH_UP = 20, 16, 28 -- m/s2, the strongest it pushes
local SLOWDOWN = 12 -- m/s2, how it plans its braking

local guide -- the lane between two edges: x, y (start), dx, dy (direction), length, z (height of the islands)
local forward -- 1: to the end of the lane, -1: to its start
local upX, upY, upZ -- the car's up direction in the last frame
local bottom -- how far the car's lowest point is below its position

local function clamp(value, low, high) return math.max(low, math.min(high, value)) end

local function findBottom()
	local nodes, lowest = v.data.nodes, math.huge
	for _, node in pairs(nodes) do lowest = math.min(lowest, node.pos.z) end
	return clamp(nodes[v.data.refNodes[0].ref].pos.z - lowest, 0, 2)
end

-- From the middle of one edge to the middle of the other, in the world. Without arguments it stops
function M.setGuide(ax, ay, bx, by, z)
	if not ax then
		guide = nil
		return
	end
	local length = math.sqrt((bx - ax) ^ 2 + (by - ay) ^ 2)
	if guide and guide.x == ax and guide.y == ay and guide.length == length then return end -- sent again, after a reset
	guide = {x = ax, y = ay, dx = (bx - ax) / length, dy = (by - ay) / length, length = length, z = z}
	forward, upX = nil, nil
end

-- Turns the car upright. Returns the rotation speed to add around the world's axes
local function level(dt)
	local x, y, z = obj:getDirectionVectorUpXYZ()
	local lastX, lastY, lastZ = upX or x, upY or y, upZ or z
	upX, upY, upZ = x, y, z
	-- how fast it tilts now: up x change of up
	local cx, cy, cz = (x - lastX) / dt, (y - lastY) / dt, (z - lastZ) / dt
	local spinX, spinY, spinZ = y * cz - z * cy, z * cx - x * cz, x * cy - y * cx
	-- the axis that turns up to the sky, its length is the sine of the angle
	local axisX, axisY = y, -x
	local sine = math.sqrt(axisX ^ 2 + axisY ^ 2)
	if sine < 0.02 and z < 0 then axisX, axisY, sine = 1, 0, 1 end -- exactly upside down, any way will do
	local speed = math.min(2.5, 3 * math.atan2(sine, z)) / math.max(sine, 0.0001)
	local part = math.min(1, 7 * dt)
	return (axisX * speed - spinX) * part, (axisY * speed - spinY) * part, -spinZ * part
end

function M.updateGFX(dt)
	if not guide or dt <= 0 or not velocityVE then return end
	local px, py, pz = obj:getPositionXYZ()
	local along = (px - guide.x) * guide.dx + (py - guide.y) * guide.dy
	if along < 0 or along > guide.length then -- on an island, where the car is the driver's
		forward, upX = nil, nil
		return
	end
	local vx, vy, vz = obj:getVelocityXYZ()
	local speed = vx * guide.dx + vy * guide.dy
	if not forward then
		local dx, dy = obj:getDirectionVectorXYZ()
		local way = math.abs(speed) > 1 and speed or dx * guide.dx + dy * guide.dy
		forward = way < 0 and -1 or 1
	elseif speed * forward < -3 then -- another car knocked it back
		forward = -forward
	end
	speed = speed * forward
	local left = forward > 0 and guide.length - along or along
	bottom = bottom or findBottom()

	-- up: hover a bit above the islands
	local missing = HEIGHT - (pz - bottom - guide.z)
	local rise = clamp(3 * missing, -4, 9)

	-- along: arrive slow enough to stop, and not before the car is high enough
	local most = math.min(FASTEST, math.sqrt(ARRIVAL ^ 2 + 2 * SLOWDOWN * math.max(0, left - 4)))
	local least = SLOWEST
	if missing > 0.6 then
		most = math.min(most, math.max(0, left - 3) / (missing / 6 + 0.25))
		least = math.min(least, most)
	end
	local go = clamp(speed, least, most)

	-- sideways: leave the course alone when it ends on the island
	local aside = (py - guide.y) * guide.dx - (px - guide.x) * guide.dy
	local drift = vy * guide.dx - vx * guide.dy
	local time = clamp(left / math.max(go, 4), 0.35, 4)
	local target = clamp(aside + drift * time, -LAND_WITHIN, LAND_WITHIN)
	local turn = (target - aside) / time
	local outwards = turn < 0 and -1 or 1 -- it still has to stop on the island: the closer to the side, the slower
	turn = outwards * math.min(math.abs(turn), 14, math.max(0, STOP_WITHIN - aside * outwards) / (time + 1.2))

	local a = clamp(go - speed, -PUSH_ALONG * dt, PUSH_ALONG * dt) * forward
	local s = clamp(turn - drift, -PUSH_ASIDE * dt, PUSH_ASIDE * dt)
	local u = clamp(rise - vz, -PUSH_UP * dt, PUSH_UP * dt)
	local wx, wy, wz = level(dt)
	-- BeamMP turns the car around its center of mass, it counts rotation the other way around
	velocityVE.addAngularVelocity(a * guide.dx - s * guide.dy, a * guide.dy + s * guide.dx, u, -wx, -wy, -wz)
end

return M
