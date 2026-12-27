-- Where a moving arena part belongs at a moment of the round. Only depends on the time, so every player's own copy is in
-- the same place. Used by lua/vehicle/extensions/sumoMover.lua (drives it) and lua/ge/extensions/SumoMovers.lua (spawns it).
-- t: seconds since the parts started moving, nil or negative while they still stand at their start.
-- Tests: tests/moverPath_test.lua
local M = {}
local pi, cos, sin, min, max = math.pi, math.cos, math.sin, math.min, math.max

M.CATCH_UP = 1.5 -- times the normal speed, for a part that is behind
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

-- a drum, log or propeller: turns all the way round a horizontal axis, like an arm does around the vertical one
M.roll = M.arm

-- The rhythm of a punch or snap: waits, winds up as a warning, goes out fast, holds and comes back.
-- Returns what it is doing and for how many seconds, and how long that takes
M.BEAT = {"wait", "warn", "out", "hold", "back"}
function M.stage(part, t)
	local p = ((t and t >= 0 and t or 0) + part.phase) % (part.wait + part.warn + part.out + part.hold + part.back)
	for _, name in ipairs(M.BEAT) do
		if p < part[name] then return name, p, part[name] end
		p = p - part[name]
	end
	return "wait", 0, part.wait
end

local function beat(part, t, travel)
	local name, p, length = M.stage(part, t)
	local from, to = 0, 0
	if name == "warn" then to = -part.windup
	elseif name == "out" then from, to = -part.windup, travel
	elseif name == "hold" then from, to = travel, travel
	elseif name == "back" then from = travel end
	if from == to then return from, 0 end
	local x = pi * p / length
	return from + (to - from) * (0.5 - 0.5 * cos(x)), t and t >= 0 and (to - from) / 2 * pi / length * sin(x) or 0
end

-- Shoots "travel" m in the direction "heading", "pitch" degrees up: a ram, a boxing glove, a launch pad (pitch 90)
function M.punch(part, t) return beat(part, t, part.travel) end

-- The same beat, but turning around the axis of a swing, from "from" to "to" degrees: jaws, flippers, a falling hammer.
-- The windup goes the other way
function M.snap(part, t)
	local way = part.to < part.from and -1 or 1
	local angle, speed = beat(part, t, math.abs(part.to - part.from))
	return math.rad(part.from + way * angle), math.rad(way * speed)
end

function M.at(part, t) return M[part.type](part, t) end

M.TURNS = {arm = true, turntable = true} -- around the vertical axis, all the way round
M.TILTS = {swing = true, snap = true, roll = true} -- around the horizontal axis that points to "heading"
M.SHIFTS = {slide = true, punch = true} -- along "heading" and "pitch"

-- the direction of a slide or punch
function M.direction(part)
	local heading, pitch = math.rad(part.heading or 0), math.rad(part.pitch or 0)
	return cos(pitch) * cos(heading), cos(pitch) * sin(heading), sin(pitch)
end

-- Where a decor part's shape goes at this state: its origin x, y, z in the world, and how it is turned: yaw around the
-- vertical axis, then tilt around its own x axis (the same as a vehicle part, see sumoMover.lua). offset: where on the part
-- the shape hangs, seen from the part. upright: the shape keeps its heading and doesn't tilt, like a gondola on a wheel.
-- spin: a shape on a turntable also turns around its own x axis, that many times as fast: a boulder that rolls round a track
function M.pose(part, state)
	local x, y, z = part.position[1], part.position[2], part.position[3]
	local heading = math.rad(part.heading or 0)
	local yaw, tilt = M.TURNS[part.type] and state or heading, M.TILTS[part.type] and state or 0
	if part.spin and M.TURNS[part.type] then tilt = (state - math.rad(part.startAngle)) * part.spin end
	if part.type == "lift" then z = z + state
	elseif M.SHIFTS[part.type] then
		local dx, dy, dz = M.direction(part)
		x, y, z = x + state * dx, y + state * dy, z + state * dz
	end
	local o = part.offset
	if o then
		local oy, oz = o[2] * cos(tilt) - o[3] * sin(tilt), o[2] * sin(tilt) + o[3] * cos(tilt)
		x, y, z = x + o[1] * cos(yaw) - oy * sin(yaw), y + o[1] * sin(yaw) + oy * cos(yaw), z + oz
	end
	if part.upright then yaw, tilt = heading, 0 end
	return x, y, z, yaw, tilt
end

-- how far the arm is ahead of its tip at this distance from the centre, in radians
function M.bend(radius) return math.tan(math.rad(M.ARM_SWEEP)) * math.log(M.ARM_TO / radius) end

-- the shortest way from one angle to another, -pi to pi
function M.turn(from, to) return (to - from + pi) % (2 * pi) - pi end

-- One step towards the target, never faster than CATCH_UP times the part's normal speed
function M.follow(part, state, target, speed, dt)
	local diff, limit
	if M.TURNS[part.type] or part.type == "roll" then
		diff, limit = M.turn(state, target), max(math.abs(speed), math.abs(part.speedStart))
	elseif part.type == "swing" then
		diff, limit = target - state, math.rad(part.angle) * 2 * pi / part.period
	elseif part.out then
		local way = part.type == "snap" and math.rad(math.abs(part.to - part.from) + part.windup) or part.travel + part.windup
		diff, limit = target - state, way / 2 * pi / part.out
	else
		diff, limit = target - state, part.travel / 2 * pi / part.move -- also while it should be waiting
	end
	limit = limit * M.CATCH_UP * dt
	return state + max(-limit, min(limit, diff))
end

return M
