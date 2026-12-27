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
print("moverPath_test: ok")
