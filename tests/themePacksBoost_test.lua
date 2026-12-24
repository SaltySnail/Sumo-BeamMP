-- Drives the real boost mod (Client/lua/controller/ab3.lua) with the settings of the Haunted Pack and Space Pack cars.
-- Run from the repo root: texlua tests/themePacksBoost_test.lua

local CARS = {
	haunted = {"burnside", "fullsize", "bastion", "roamer"},
	space = {"sbr", "scintilla", "vivace", "sunburst2"},
}
local DT = 1 / 50

local function readSettings(car, pack)
	local file = assert(io.open("Client/vehicles/" .. car .. "/" .. pack .. "boostfx.jbeam"))
	local text = file:read("*a")
	file:close()
	local settings = assert(text:match('%["ab3", (%b{})%]'), "no ab3 settings for " .. car)
	return assert(load("return " .. settings:gsub('"([%w]+)":', "%1=")))()
end

-- Just enough of the game for the mod to run. world holds what a test changes and measures.
local function newCar(settings)
	local world = {push = 0, speed = 10, slip = 0, air = false, exploded = false}
	local vec = {}
	vec.__index = vec
	local function v3(x, y, z) return setmetatable({x = x, y = y, z = z}, vec) end
	vec.normalized = function(a) return a end
	vec.dot = function(a, b) return a.x * b.x + a.y * b.y + a.z * b.z end
	vec.__mul = function(a, b) return type(b) == "number" and v3(a.x * b, a.y * b, a.z * b) or v3(a * b.x, a * b.y, a * b.z) end
	vec.__add = function(a, b) return v3(a.x + b.x, a.y + b.y, a.z + b.z) end

	local function wheel(i) return {node1 = "w" .. i, node2 = "n" .. i, nodes = {}, contactMaterialID1 = -1, contactMaterialID2 = -1} end
	local wheelList = {[0] = wheel(0), wheel(1), wheel(2), wheel(3)}
	local env = setmetatable({}, {__index = _G})
	world.env = env
	env.vec3 = v3
	env.clamp = function(x, low, high) return math.min(math.max(x, low), high) end
	env.deepcopy = function(t) local c = {} for k, v in pairs(t) do c[k] = v end return c end
	env.log = function(_, _, message) error(message) end
	env.wheels = {wheels = wheelList}
	env.powertrain = {getDevice = function(name)
		if name == "mainEngine" then return {torqueCurve = {100, 100}, maxTorqueRating = 1, maxPhysicalAV = 1, applyRevLimiter = function() end, engineBlockNodes = {}} end
		if name == "gearbox" then return {lockTorque = 100} end
	end}
	env.v = {data = {nodes = {[0] = {name = "hood", cid = 0}}, refNodes = {[0] = {ref = 0, up = 1, back = 2}}}}
	env.electrics = {values = {gearIndex = 1, brake = 0, throttle = 1, rpm = 1000}}
	env.beamstate = {breakAllBreakgroups = function() world.exploded = true end}
	env.sounds = {playSoundOnceFollowNode = function() end}
	env.extensions = {ui_simplePowertrainControl = {setButton = function() end}}
	env.obj = setmetatable({
		getNodesVector = function(_, a) return a == 2 and v3(0, 1, 0) or v3(0, 0, 1) end,
		getSmoothRefVelocityXYZ = function() return math.sin(math.rad(world.slip)), math.cos(math.rad(world.slip)), 0 end,
		calcBeamStats = function() return {total_weight = 1000} end,
		inWater = function() return false end,
		applyForce = function(_, _, _, force) world.push = math.max(world.push, math.abs(force)) end,
	}, {__index = function() return function() return 0 end end})

	local mod = assert(loadfile("Client/lua/controller/ab3.lua", "t", env))()
	mod.init(settings)
	mod.reset()

	function world.run(seconds, button) -- returns how long the car was pushed and the hardest push, as a strength
		if button then mod.abInputDown() else mod.abInputUp() end
		local pushed, hardest = 0, 0
		for _ = 1, math.floor(seconds / DT + 0.5) do
			env.electrics.values.airspeed = world.speed
			for i = 0, 3 do wheelList[i].contactMaterialID1 = world.air and -1 or 1 end
			mod.updateGFX(DT)
			world.push = 0
			mod.update(DT)
			if world.push > 0 then pushed = pushed + DT end
			hardest = math.max(hardest, world.push / 1000)
		end
		return pushed, hardest
	end
	world.run(4, false)
	return world
end

local count = 0
local function check(ok, car, what)
	assert(ok, car .. ": " .. what)
	count = count + 1
end
local function near(a, b, slack) return math.abs(a - b) <= (slack or 0.1) end

for _, car in ipairs(CARS.haunted) do
	local settings = readSettings(car, "haunted")
	local world = newCar(settings)
	local pushed = world.run(settings.useTime, true)
	check(pushed > settings.useTime - 0.3, car, "holding the button should keep pushing until the engine is hot")
	check(not world.exploded and world.run(1, false) < 0.1, car, "letting go should stop the push")
	check(world.run(1, true) > 0.5, car, "boost should be available again right after a short break")

	world = newCar(settings)
	world.run(settings.useTime + settings.critTime + 1, true)
	check(world.exploded, car, "holding it too long should blow up the engine")
	check(world.run(2, true) == 0, car, "a blown engine should not boost")

	local function pushAfterCooling(air) -- heat it up, cool for 2.5 seconds, then see how long it lasts until it blows up
		world = newCar(settings)
		world.run(settings.useTime, true)
		world.air = air
		world.run(2.5, false)
		world.air = false
		return (world.run(20, true))
	end
	check(pushAfterCooling(true) > pushAfterCooling(false) + 0.5, car, "cooling should be faster in the air")
end

for _, car in ipairs(CARS.space) do
	local settings = readSettings(car, "space")
	local PUSH_AND_PAUSE = settings.delayTime + settings.useTime + settings.lockoutTime + 0.3 -- a press during the pause does nothing
	local strength
	local function tap(world) world.run(0.1, true) return world.run(PUSH_AND_PAUSE, false) end
	local function doubleTap(world)
		world.run(0.1, true)
		world.run(0.1, false)
		world.run(0.1, true)
		return world.run(PUSH_AND_PAUSE, false)
	end
	local function fill(world, seconds)
		world.slip = 40
		world.run(seconds, false)
		world.slip = 0
	end

	local world = newCar(settings)
	local pushed
	pushed, strength = tap(world) -- the mod only fires a stored charge when the tank being filled isn't empty, hence startingPercent
	check(near(pushed, settings.useTime), car, "every round should start with one charge, pushed for " .. pushed)
	check(tap(world) == 0, car, "the charge should be used up")
	world.run(10, false)
	check(tap(world) == 0, car, "driving straight should not charge")
	world.air = true
	world.run(settings.chargeAirTime + settings.chargeAirMinTime + 0.2, false)
	world.air = false
	check(near(tap(world), settings.useTime), car, "a jump should fill a charge")

	world = newCar(settings)
	fill(world, 20)
	for i = 1, 3 do
		local time, push = tap(world)
		check(near(time, settings.useTime) and near(push, strength), car, "charge " .. i .. " of 3 should be a normal push, was " .. time .. "s at " .. push)
	end
	check(tap(world) == 0, car, "there should be three charges at most")

	fill(world, 20)
	local time, push = doubleTap(world)
	check(near(push, strength * 3) and near(time, settings.useTime), car, "a double tap should fire all three at once, was " .. time .. "s at " .. push .. " instead of " .. strength * 3)
	check(tap(world) == 0, car, "a double tap should use every charge")
	fill(world, settings.chargeSlipTime + 0.3)
	time, push = tap(world)
	check(near(push, strength), car, "a single push after a double tap should be normal again, was " .. push)
end

print("themePacksBoost_test: " .. count .. " checks passed")
