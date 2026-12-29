-- Tests for Client/lua/common/sumoSceneDriver.lua: cars of a very simple simulation drive the steps of a scene.
-- Run from the repository root: nvim -l tests/sumoSceneDriver_test.lua
local driving = dofile("Client/lua/common/sumoSceneDriver.lua")
local scenes = dofile("Client/lua/common/sumoScene.lua")
local DT = 1 / 60

local function step(kind, values)
	local result = scenes.newStep(kind)
	for key, value in pairs(values or {}) do result[key] = value end
	return result
end

-- list: {x, y, heading (radians, 0 is +y, to the right is positive), steps}
local function simulate(list, seconds, goal, each)
	local cars, drivers, speeds, log = {}, {}, {}, {}
	for i, c in ipairs(list) do
		cars[i] = {x = c[1], y = c[2], heading = c[3], half = 2.2, fx = math.sin(c[3]), fy = math.cos(c[3]), vx = 0, vy = 0}
		drivers[i], speeds[i], log[i] = driving.new(c[4], goal), 0, {boost = 0, closest = 1e9, doneAt = nil}
	end
	local now = 0
	while now < seconds do
		local outs = {}
		for i in ipairs(cars) do outs[i] = driving.update(drivers[i], DT, now, cars, i) end
		for i, car in ipairs(cars) do
			local out, v = outs[i], speeds[i]
			for _, name in ipairs({"throttle", "brake", "park"}) do assert(out[name] >= 0 and out[name] <= 1, name) end
			assert(out.steer >= -1 and out.steer <= 1 and out.steer == out.steer)
			local a = out.throttle * 9 + (out.boost and 15 or 0) - v * 0.05
			if out.brake > 0 then a = a - out.brake * (v > 0.1 and 10 or 5) end -- the brake reverses at standstill
			v = v + a * DT
			if out.park == 1 and math.abs(v) < 2 then v = 0 end
			speeds[i] = v
			car.heading = car.heading + out.steer * math.min(0.55, 2.6 * 8 / math.max(1, v * v)) * v / 2.6 * DT
			car.fx, car.fy = math.sin(car.heading), math.cos(car.heading)
			car.vx, car.vy = car.fx * v, car.fy * v
			car.x, car.y = car.x + car.vx * DT, car.y + car.vy * DT
			if out.boost then log[i].boost, log[i].boostAt = log[i].boost + DT, log[i].boostAt or now end
			if driving.isDone(drivers[i]) and not log[i].doneAt then log[i].doneAt = now end
		end
		if cars[2] then log.closest = math.min(log.closest or 1e9, math.sqrt((cars[1].x - cars[2].x) ^ 2 + (cars[1].y - cars[2].y) ^ 2)) end
		if each then each(now, cars, outs, speeds, drivers) end
		now = now + DT
	end
	return cars, log, speeds
end

-- points in every direction, also behind it, and it stands still afterwards
for degrees = -180, 180, 30 do
	local x, y = 60 * math.sin(math.rad(degrees)), 60 * math.cos(math.rad(degrees))
	local closest = 1e9
	local _, log, speeds = simulate({{0, 0, 0, {step("drive", {to = {x, y, 0}, speed = 50})}}}, 30, nil, function(_, cars)
		closest = math.min(closest, math.sqrt((cars[1].x - x) ^ 2 + (cars[1].y - y) ^ 2))
	end)
	assert(closest < 12, degrees .. " degrees: came no closer than " .. closest)
	assert(log[1].doneAt and speeds[1] == 0, degrees .. " degrees: did not stop")
end

-- steps come one after the other
local _, log = simulate({{0, 0, 0, {step("wait", {time = 2}), step("straight", {time = 3})}}}, 8, nil, function(now, cars)
	if now < 1.9 then assert(cars[1].y == 0, "it waits") end
end)
assert(math.abs(log[1].doneAt - 5) < 0.1, "2 + 3 s")

-- arrives at the time that was asked for, whatever the distance
for _, distance in ipairs({60, 100}) do
	_, log = simulate({{0, 0, 0, {step("drive", {to = {0, distance, 0}, arrive = 8})}}}, 14)
	assert(math.abs(log[1].doneAt - 8) < 1, distance .. " m took " .. log[1].doneAt)
end

-- two cars that ram each other meet in the middle, and boost when they are close
local cars
cars, log = simulate({
	{0, 0, 0, {step("ram", {car = 2, boost = "near", near = 40})}},
	{3, 120, math.pi, {step("ram", {car = 1, boost = "near", near = 40})}},
}, 12)
assert(log.closest < 5.5, "they hit, closest " .. log.closest)
assert(math.abs(log[1].boost - 1.5) < 0.1 and log[1].boostAt > 2, "one boost, not from the start")

-- a car that drives past is hit as well
_, log = simulate({
	{0, 0, 0, {step("ram", {speed = 90})}},
	{-50, 50, math.pi / 2, {step("straight", {speed = 40, time = 20})}},
}, 15)
assert(log.closest < 5.5, "crossing, closest " .. log.closest)

-- a boost right away starts in the first frame. The goal is that of the scene
_, log = simulate({{0, 0, 0, {step("goal", {boost = "start"})}}}, 10, {0, 80, 0})
assert(log[1].boostAt == 0 and log[1].doneAt, "goal")

-- the boost lasts as long as the step says, also when the next step has begun
_, log = simulate({{0, 0, 0, {step("straight", {boost = "start", hold = 4, time = 1}), step("straight", {time = 6})}}}, 10)
assert(math.abs(log[1].boost - 4) < 0.1, "4 s of boost")
_, log = simulate({{0, 0, 0, {step("goal")}}}, 1)
assert(log[1].doneAt == 0, "no goal: goes on")

-- backwards, in circles, braking
cars = simulate({{0, 0, 0, {step("reverse", {time = 3})}}}, 3)
assert(cars[1].y < -5, "backwards")
local least, most = 1e9, -1e9
simulate({{0, 0, 0, {step("circle", {time = 20, turn = -1, speed = 20})}}}, 20, nil, function(_, c) least, most = math.min(least, c[1].x), math.max(most, c[1].x) end)
assert(least < -5 and most < 2, "circles to the left")
local _, brakeLog, speeds = simulate({{0, 0, 0, {step("straight", {time = 3}), step("brake")}}}, 9)
assert(brakeLog[1].doneAt > 3 and brakeLog[1].doneAt < 6 and speeds[1] == 0, "brakes")

-- a car that is gone does nothing, and nobody chases it
local driver = driving.new({step("ram", {car = 2})})
assert(driving.update(driver, DT, 0, {{x = 0, y = 0, fx = 0, fy = 1, vx = 0, vy = 0}}, 1).throttle == 0 and driving.isDone(driver))
assert(driving.update(driving.new({}), DT, 0, {}, 1).throttle == 0)
print("sumoSceneDriver_test OK")
