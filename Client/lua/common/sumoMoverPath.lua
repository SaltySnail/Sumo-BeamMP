-- Where a moving arena part belongs at a moment of the round. Only depends on the time, so every player's own copy is in
-- the same place. Used by lua/vehicle/extensions/sumoMover.lua (drives it) and lua/ge/extensions/SumoMovers.lua (spawns it).
-- t: seconds since the parts started moving, nil or negative while they still stand at their start.
-- Tests: tests/moverPath_test.lua
local M = {}
local pi, cos, sin, min, max = math.pi, math.cos, math.sin, math.min, math.max

M.CATCH_UP = 1.5 -- times the normal speed, for a part that is behind
local SLOWEST_LIFT = 0.5 -- m/s, a lift that is behind also moves while it should be waiting
M.QUARTER_TURN = pi / 2

-- The arm's shape, the same as in tools/carousel/build_parts.py. It bends backwards: a car it hits slides out along it.
M.ARM_FROM, M.ARM_TO, M.ARM_SWEEP = 2, 18, 30 -- m, m, degrees its front face points outwards

-- angle in radians (0 is +x, counterclockwise) and speed in rad/s
function M.arm(part, t)
	local angle = math.rad(part.startAngle)
	if not t or t < 0 then return angle, 0 end
	local gain = (part.speedEnd - part.speedStart) / part.speedUpTime
	local faster = min(t, part.speedUpTime)
	return angle + part.speedStart * t + gain * faster * faster / 2 + gain * faster * (t - faster), part.speedStart + gain * faster
end

-- height above the part's position in m and speed in m/s
function M.lift(part, t)
	local moving = t and t >= 0
	local p = ((moving and t or 0) + part.phase) % (2 * (part.wait + part.move))
	local direction, bottom = 1, 0
	if p >= part.wait + part.move then -- the way down is the way up, upside down
		p, direction, bottom = p - part.wait - part.move, -1, part.travel
	end
	local x = max(0, p - part.wait) / part.move
	local speed = moving and x > 0 and direction * part.travel / 2 * pi / part.move * sin(pi * x) or 0
	return bottom + direction * part.travel * (0.5 - 0.5 * cos(pi * x)), speed
end

-- like a lift, but over "travel" metres in the direction "heading" (degrees, 0 is +x, counterclockwise)
M.slide = M.lift

-- a round platform that carries cars around: the same turning as an arm, but always solid
M.turntable = M.arm

-- Hangs or lies on a horizontal axis and swings "angle" degrees to both sides once per "period" s.
-- Starts hanging still at the angle that belongs to its phase (s ahead).
function M.swing(part, t)
	local moving = t and t >= 0
	local w = 2 * pi / part.period
	local x = w * ((moving and t or 0) + part.phase)
	return math.rad(part.angle) * sin(x), moving and math.rad(part.angle) * w * cos(x) or 0
end

function M.at(part, t) return M[part.type](part, t) end

M.TURNS = {arm = true, turntable = true} -- around the vertical axis, all the way round

-- how far the arm is ahead of its tip at this distance from the centre, in radians
function M.bend(radius) return math.tan(math.rad(M.ARM_SWEEP)) * math.log(M.ARM_TO / radius) end

-- the shortest way from one angle to another, -pi to pi
function M.turn(from, to) return (to - from + pi) % (2 * pi) - pi end

-- One step towards the target, never faster than CATCH_UP times the part's normal speed
function M.follow(part, state, target, speed, dt)
	local diff, limit
	if M.TURNS[part.type] then
		diff, limit = M.turn(state, target), max(math.abs(speed), math.abs(part.speedStart))
	elseif part.type == "swing" then
		diff, limit = target - state, math.rad(part.angle) * 2 * pi / part.period
	else
		diff, limit = target - state, max(math.abs(speed), SLOWEST_LIFT)
	end
	limit = limit * M.CATCH_UP * dt
	return state + max(-limit, min(limit, diff))
end

return M
