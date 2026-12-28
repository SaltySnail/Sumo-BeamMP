-- The path of the moving arena parts. Run from the repository root with Neovim: nvim -l tests/moverPath_test.lua
local path = dofile("Client/lua/common/sumoMoverPath.lua")
local arm = {type = "arm", startAngle = -90, speedStart = 0.3, speedEnd = 0.55, speedUpTime = 240}
local lift = {type = "lift", travel = 4, wait = 3, move = 4, phase = 0}
local lift2 = {type = "lift", travel = 4, wait = 3, move = 4, phase = 7}
local function near(a, b, margin) assert(math.abs(a - b) <= (margin or 1e-9), a .. " should be " .. b) end

for _, t in ipairs({false, -5, 0}) do
	near(path.arm(arm, t or nil), -math.pi / 2)
	near(path.lift(lift, t or nil), 0)
	near(path.lift(lift2, t or nil), 4)
end
near(select(2, path.arm(arm, -5)), 0)
near(select(2, path.arm(arm, 0)), 0.3)
near(select(2, path.arm(arm, 240)), 0.55)
near(select(2, path.arm(arm, 299)), 0.55)

local angle, dt = -math.pi / 2, 0.01
for i = 1, 30000 do
	angle = angle + select(2, path.arm(arm, (i - 0.5) * dt)) * dt
	if i % 1000 == 0 then near(path.arm(arm, i * dt), angle, 0.001) end
end

for _, t in ipairs({0, 1.5, 3, 14, 15}) do near(path.lift(lift, t), 0) end
for _, t in ipairs({7, 8, 10, 21}) do near(path.lift(lift, t), 4) end
near(path.lift(lift, 5), 2)
near(path.lift(lift, 12), 2)
local last = path.lift(lift, 0)
for i = 1, 3000 do
	local height, speed = path.lift(lift, i * dt)
	assert(math.abs(height - last) <= 0.0158, "the lift jumps")
	near((height - last) / dt, speed, 0.02)
	near(height + path.lift(lift2, i * dt), 4, 1e-6) -- one is up when the other is down
	last = height
end

-- catching up: at most 1.5 times as fast, over the shortest side, without overshooting
local step = path.follow(arm, 0, 1, 0.4, 0.1)
near(step, 0.06)
near(path.follow(arm, 0, 2 * math.pi - 1, 0.4, 0.1), -0.06)
near(path.follow(arm, 0.1, 0.11, 0.4, 0.1), 0.11)
near(path.follow(lift, 0, 4, 1.5, 0.1), 1.5 * math.pi / 2 * 0.1)
near(path.follow(lift, 3.99, 4, 0, 0.1), 4)
near(path.follow(lift, 0, 4, 0, 0.1), 1.5 * math.pi / 2 * 0.1) -- also while it should be waiting at the top
-- swings, slides and turntables
local swing = {type = "swing", angle = 30, period = 6, phase = 1.5}
near(path.swing(swing, nil), math.rad(30))
near(path.swing(swing, 3), -math.rad(30))
near(path.swing(swing, 1.5), 0)
near(select(2, path.swing(swing, 1.5)), -math.rad(30) * 2 * math.pi / 6)
near(path.follow(swing, 0, 1, 0, 0.1), 1.5 * math.rad(30) * 2 * math.pi / 6 * 0.1)
near(path.slide({travel = 12, wait = 2, move = 5, phase = 0}, 4.5), 6)
local back = {type = "turntable", startAngle = 0, speedStart = -0.3, speedEnd = -0.3, speedUpTime = 1}
near(path.turntable(back, 10), -3)
near(path.follow(back, 0, -1, -0.3, 0.1), -0.045)
-- punch and snap: the speed belongs to the movement, it winds up the other way and never jumps
local punch = {type = "punch", heading = 90, pitch = 30, travel = 8, windup = 0.3, wait = 2, warn = 1, out = 0.5, hold = 0.7, back = 3, phase = 0.4}
local snap = {type = "snap", heading = 0, from = 50, to = -5, windup = 6, wait = 2, warn = 1, out = 0.4, hold = 1, back = 2, phase = 0}
for _, part in ipairs({punch, snap}) do
	local low, high, last = 1e9, -1e9, path.at(part, 0)
	for i = 1, 40000 do
		local t = i / 2000
		local state, speed = path.at(part, t)
		assert(math.abs(state - last) < 0.02, "no jump")
		assert(math.abs((path.at(part, t + 1e-5) - path.at(part, t - 1e-5)) / 2e-5 - speed) < 0.1, "speed")
		low, high, last = math.min(low, state), math.max(high, state), state
	end
	if part == punch then assert(math.abs(low + 0.3) < 1e-6 and math.abs(high - 8) < 1e-6)
	else assert(math.abs(low - math.rad(-5)) < 1e-6 and math.abs(high - math.rad(56)) < 1e-6) end
end
assert(path.stage(punch, 1.7) == "warn" and path.stage(punch, 2.7) == "out" and path.stage(punch, nil) == "wait")
local dx, dy, dz = path.direction(punch)
assert(math.abs(dx) < 1e-9 and math.abs(dy - math.cos(math.rad(30))) < 1e-9 and math.abs(dz - 0.5) < 1e-9)
-- decor poses: a wheel turning around x, with a gondola that hangs upright at the top
local wheel = {type = "roll", position = {10, 20, 30}, heading = 90}
local x, y, z, yaw, tilt = path.pose(wheel, 0.5)
assert(x == 10 and y == 20 and z == 30 and math.abs(yaw - math.pi / 2) < 1e-9 and tilt == 0.5)
local gondola = {type = "roll", position = {0, 0, 0}, heading = 0, offset = {0, 13, 0}, upright = true}
x, y, z, yaw, tilt = path.pose(gondola, math.pi / 2) -- a quarter turn: from +y to the top
near(x, 0) near(y, 0) near(z, 13) near(yaw, 0) near(tilt, 0)
-- a boulder rolls round a track: it stays on it, and turns 10 times around the line to the middle in one round
local boulder = {type = "turntable", position = {1, 2, 4}, startAngle = 90, offset = {40, 0, 0}, spin = -10}
x, y, z, yaw, tilt = path.pose(boulder, math.rad(90))
near(x, 1) near(y, 42) near(z, 4) near(yaw, math.pi / 2) near(tilt, 0)
x, y, z, yaw, tilt = path.pose(boulder, math.rad(180))
near(x, -39) near(y, 2) near(z, 4) near(yaw, math.pi) near(tilt, -5 * math.pi)
x, y, z, yaw = path.pose({type = "turntable", position = {0, 0, 1}, offset = {2, 0, 0}}, math.pi / 2)
near(x, 0) near(y, 2) near(z, 1) near(yaw, math.pi / 2)
x, y, z = path.pose({type = "lift", position = {0, 0, 1}}, 3)
near(z, 4)
x, y, z = path.pose({type = "punch", position = {0, 0, 0}, heading = 90, pitch = 0}, 2)
near(x, 0) near(y, 2)
print("moverPath_test: ok")
