-- Drives a car of a scene (sumoScene.lua): goes through its steps and says what to do with the pedals and the wheel. Only
-- numbers in and out, no game functions, so it can be tested: tests/sumoSceneDriver_test.lua.
-- SumoScenes.lua calls update every frame with where all the cars are.
local M = {}
local sqrt, abs, max, min = math.sqrt, math.abs, math.max, math.min

local WITHIN = 4 -- m from a point where it has been reached
local PASSED = 12 -- m, a point this close that is behind the car was missed: go on
local TOUCHING = 1 -- m more than both cars' half lengths is a hit
local PUSH = 1 -- s it keeps pushing after a hit
local STANDS = 0.5 -- m/s
local BOOST_TIME = 1.5 -- s the button is held. A flame boost of the holiday cars overheats when it is held much longer
local SLOWEST, FASTEST = 2, 60 -- m/s, for a car that has to arrive at a certain time
local LONGEST_DRIVE = 60 -- s to reach a point, a car that is stuck goes on with its next step then

local function turnTo(car, x, y) -- how far to the right a place is, in radians, and how far away
	local dx, dy = x - car.x, y - car.y
	local distance = sqrt(dx * dx + dy * dy)
	local length = max(1e-6, sqrt(car.fx * car.fx + car.fy * car.fy))
	local fx, fy = car.fx / length, car.fy / length
	return math.atan2(dx * fy - dy * fx, dx * fx + dy * fy), distance
end

local function forwardSpeed(car) -- m/s, negative backwards
	local length = max(1e-6, sqrt(car.fx * car.fx + car.fy * car.fy))
	return (car.vx * car.fx + car.vy * car.fy) / length
end

local function clamp(value, low, high) return max(low, min(high, value)) end

local function steer(angle, speed) -- to the right is positive. Gentler at speed, or it swerves
	return clamp(angle * 2.2 / (1 + max(0, abs(speed) - 8) * 0.05), -1, 1)
end

local function pedals(out, wanted, speed) -- m/s
	local diff = wanted - speed
	if diff >= 0 then out.throttle = clamp(0.25 + diff * 0.4, 0, 1)
	elseif diff < -3 then out.brake = clamp(-diff * 0.1, 0, 1) end
	return out
end

local function stand(out, speed) -- a brake that is held at standstill is the reverse gear
	if abs(speed) > STANDS then
		if speed > 0 then out.brake = 1 else out.throttle = 0.5 end
	else out.park = 1 end
	return out
end

local function controls() return {throttle = 0, brake = 0, steer = 0, park = 0, boost = false} end

-- steps: of the car, goal: {x, y, z} or nil
function M.new(steps, goal) return {steps = steps, goal = goal, index = 1, time = 0} end

function M.isDone(driver) return driver.steps[driver.index] == nil end

local function next(driver)
	driver.index, driver.time, driver.hitAt, driver.heading, driver.boosted = driver.index + 1, 0, nil, nil, nil
end

local function nearest(cars, own)
	local best, distance
	for i, car in pairs(cars) do
		if i ~= own then
			local d = (car.x - cars[own].x) ^ 2 + (car.y - cars[own].y) ^ 2
			if not distance or d < distance then best, distance = i, d end
		end
	end
	return best
end

local function targetSpeed(driver, step, distance, now)
	if (step.arrive or 0) > 0 then return clamp(distance / max(0.2, step.arrive - now), SLOWEST, FASTEST) end
	return step.speed / 3.6
end

local ACTIONS = {}

function ACTIONS.wait(driver, step, out, own, speed)
	return stand(out, speed), driver.time >= step.time
end

function ACTIONS.brake(driver, step, out, own, speed)
	return stand(out, speed), abs(speed) < STANDS or driver.time >= step.time
end

local function driveTo(driver, step, out, own, speed, now, place)
	local angle, distance = turnTo(own, place[1], place[2])
	local wanted = targetSpeed(driver, step, distance, now)
	if abs(angle) > 1 then wanted = min(wanted, distance < 20 and 5 or 8) end -- it can't make that turn at full speed, and would drive around a point close by
	out.steer = steer(angle, speed)
	pedals(out, wanted, speed)
	return out, distance < WITHIN or (distance < PASSED and abs(angle) > math.pi / 2) or driver.time >= LONGEST_DRIVE, distance
end

function ACTIONS.drive(driver, step, out, own, speed, now) return driveTo(driver, step, out, own, speed, now, step.to) end

function ACTIONS.goal(driver, step, out, own, speed, now)
	if not driver.goal then return stand(out, speed), true end
	return driveTo(driver, step, out, own, speed, now, driver.goal)
end

function ACTIONS.ram(driver, step, out, own, speed, now, cars, index)
	local other = cars[step.car > 0 and step.car or driver.victim or 0]
	if step.car == 0 and not other then -- the one that was nearest when the step began, or its hunt changes all the time
		driver.victim = nearest(cars, index)
		other = cars[driver.victim]
	end
	if not other then return stand(out, speed), true end
	local _, distance = turnTo(own, other.x, other.y)
	-- where it will be when we get there
	local ahead = min(1.5, distance / max(5, abs(speed)))
	local angle = turnTo(own, other.x + other.vx * ahead, other.y + other.vy * ahead)
	if distance < 6 then angle = turnTo(own, other.x, other.y) end
	out.steer = steer(angle, speed)
	pedals(out, abs(angle) > 1 and min(step.speed / 3.6, 8) or step.speed / 3.6, speed)
	if not driver.hitAt and distance < (own.half or 2.2) + (other.half or 2.2) + TOUCHING then driver.hitAt = driver.time end
	local done = driver.time >= step.time or (driver.hitAt and driver.time - driver.hitAt >= PUSH)
	if done then driver.victim = nil end
	return out, done, distance
end

function ACTIONS.straight(driver, step, out, own, speed)
	driver.heading = driver.heading or {own.fx, own.fy}
	out.steer = steer(turnTo(own, own.x + driver.heading[1] * 100, own.y + driver.heading[2] * 100), speed)
	return pedals(out, step.speed / 3.6, speed), driver.time >= step.time, 0
end

function ACTIONS.circle(driver, step, out, own, speed)
	out.steer = step.turn
	return pedals(out, step.speed / 3.6, speed), driver.time >= step.time
end

function ACTIONS.reverse(driver, step, out, own, speed)
	if speed > -step.speed / 3.6 then out.brake = 1 end -- the automatic gearbox reverses with the brake
	return out, driver.time >= step.time
end

-- What the car does now. now: s since the cars started, cars: list of {x, y, fx, fy (its nose), vx, vy, half (its length)},
-- index: which one this is. Returns {throttle, brake, steer (1 is right), park, boost}
function M.update(driver, dt, now, cars, index)
	local own, out = cars[index], nil
	if not own then return controls() end
	local speed = forwardSpeed(own)
	driver.time = driver.time + dt
	for _ = 1, #driver.steps + 1 do -- a step that is done at once does not cost a frame
		local step = driver.steps[driver.index]
		if not step then break end
		local done, distance
		out, done, distance = ACTIONS[step["do"]](driver, step, controls(), own, speed, now, cars, index)
		if step.boost and step.boost ~= "none" and not driver.boosted and distance and (step.boost == "start" or distance <= step.near) then
			driver.boosted, driver.boostUntil = true, now + BOOST_TIME
		end
		if not done then break end
		next(driver)
		out = nil
	end
	out = out or stand(controls(), speed) -- after the last step
	out.boost = driver.boostUntil ~= nil and now < driver.boostUntil
	if out.boost then out.brake = 0 end -- braking stops a boost
	return out
end

return M
