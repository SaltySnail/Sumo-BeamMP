-- Drives the real boost mod (Client/lua/controller/ab3.lua) with the settings of the Haunted Pack, Space Pack and
-- Meme Pack and Superhero Pack cars. The meme and hero cars also run the real lua/controller/sumoMemeBoost.lua next to it.
-- Run from the repo root: texlua tests/themePacksBoost_test.lua

local CARS = {
	haunted = {"burnside", "fullsize", "bastion", "roamer"},
	space = {"sbr", "scintilla", "vivace", "sunburst2"},
	meme = {"autobello", "pigeon", "fullsize", "van"},
}
local DT = 1 / 50

local function readSettings(car, pack, controller, part) -- part: the one to read when the file has more than one
	controller = controller or "ab3"
	local file = assert(io.open("Client/vehicles/" .. car .. "/" .. pack .. "boostfx.jbeam"))
	local text = file:read("*a")
	file:close()
	if part then text = text:sub((assert(text:find('"' .. part .. '"', 1, true), "no part " .. part))) end
	local settings = assert(text:match('%["' .. controller .. '", (%b{})%]'), "no " .. controller .. " settings for " .. car)
	return assert(load("return " .. settings:gsub('"([%w]+)":', "%1=")))()
end

-- Just enough of the game for the mod to run. world holds what a test changes and measures.
local function newCar(settings, memeSettings)
	local world = {push = 0, speed = memeSettings and 0 or 10, time = 0, fired = {}, slip = 0, air = false, exploded = false}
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
	local meme
	if memeSettings then
		env.controller = {getController = function(name) return name == "ab3" and mod or nil end}
		env.jsonEncode = function(message) table.insert(world.fired, {time = world.time, message = message}) return "" end
		meme = assert(loadfile("Client/lua/controller/sumoMemeBoost.lua", "t", env))()
		meme.init(memeSettings)
		meme.reset()
	end

	function world.run(seconds, button) -- returns how long the car was pushed and the hardest push, as a strength
		if button then mod.abInputDown() else mod.abInputUp() end
		local pushed, hardest = 0, 0
		for _ = 1, math.floor(seconds / DT + 0.5) do
			env.electrics.values.airspeed = world.speed
			for i = 0, 3 do wheelList[i].contactMaterialID1 = world.air and -1 or 1 end
			mod.updateGFX(DT)
			if meme then meme.updateGFX(DT) end
			world.time = world.time + DT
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

local MIN_GAP = 0.75 -- lua/ge/extensions/SumoMemeBoost.lua ignores a boost sooner than this after the last one
local MEME_KINDS = {autobello = "sneeze", pigeon = "boing", fullsize = "honk", van = "slam"}
for _, car in ipairs(CARS.meme) do
	local settings, memeSettings = readSettings(car, "meme"), readSettings(car, "meme", "sumoMemeBoost")
	local world, pushed
	local function start() world, pushed = newCar(settings, memeSettings), 0 end -- has stood still for 4 seconds
	local function run(seconds, button) pushed = pushed + world.run(seconds, button) end
	local function tap() -- how many boosts one press gives
		local before = #world.fired
		run(0.1, true)
		run(settings.delayTime + settings.useTime + settings.lockoutTime + 0.3, false)
		return #world.fired - before
	end
	local function mash(seconds) -- presses as fast as possible, returns how many boosts that gives
		local before = #world.fired
		for _ = 1, seconds * 5 do
			run(0.1, true)
			run(0.1, false)
		end
		return #world.fired - before
	end

	start()
	if settings.multitank > 1 then -- charged by driving
		check(tap() == 1, car, "every round should start with one charge")
		check(tap() == 0, car, "the charge should be used up")
		run(20, false)
		check(tap() == 0, car, "standing still should not charge")
		world.speed = 10
		run(settings.chargePureTime * settings.multitank + 2, false)
		world.speed = 0
		check(mash(5) == settings.multitank, car, "driving should fill every charge")
		world.speed, world.slip = 10, 40
		run(settings.chargeSlipTime, false)
		world.speed, world.slip = 0, 0
		check(tap() == 1, car, "drifting should charge faster than driving")
	else -- refills itself
		check(tap() == 0, car, "it should not be ready right at the start")
		run(settings.chargePureTime, false)
		check(tap() == 1, car, "it should refill while standing still")
		check(tap() == 0, car, "the charge should be used up")
		run(settings.chargePureTime * 4, false)
		check(mash(3) == 1, car, "waiting longer should not store more than one")
	end
	check(pushed == 0, car, "the boost mod itself should not push")
	for i, fired in ipairs(world.fired) do
		check(fired.message.kind == MEME_KINDS[car], car, "wrong boost: " .. fired.message.kind)
		for field, value in pairs(memeSettings) do check(fired.message[field] == value, car, field .. " should come from the jbeam") end
		check(i == 1 or fired.time - world.fired[i - 1].time > MIN_GAP, car, "two boosts too close, the second would be ignored")
	end
end

-- Superhero Pack: one charge that refills itself in 8 s, standing still or driving, the first one after 5 s
local HEROES = {hurry = {"etkc", "dash"}, boulder = {"etk800", "pound"}, rivet = {"etk800", "coil"},
	midnight = {"vivace", "grapple"}, gale = {"vivace", "updraft"}}
for key, hero in pairs(HEROES) do
	local car, part = hero[1], "boostfx_hero_" .. key
	local settings, heroSettings = readSettings(car, "hero", nil, part), readSettings(car, "hero", "sumoMemeBoost", part)
	local world = newCar(settings, heroSettings) -- has stood still for 4 seconds
	local pushed = 0
	local function run(seconds, button) pushed = pushed + world.run(seconds, button) end
	local function mash(seconds)
		local before = #world.fired
		for _ = 1, seconds * 5 do
			run(0.1, true)
			run(0.1, false)
		end
		return #world.fired - before
	end
	check(mash(0.6) == 0, key, "it should not be ready in the first 4 seconds")
	while #world.fired == 0 and world.time < 10 do mash(0.2) end
	check(#world.fired == 1 and near(world.fired[1].time, 5, 0.3), key, "the first power should come after 5 s, came at " .. tostring(world.fired[1] and world.fired[1].time))
	check(mash(6) == 0, key, "only one charge, refilled in 8 s, not 6")
	-- it charges again once the boost and its lockout are over (delayTime + useTime + lockoutTime = 1.15 s)
	check(mash(4) == 1, key, "refilled 8 s after the lockout")
	world.speed = 20
	run(8.5, false)
	world.speed = 0
	check(mash(1) == 1, key, "also refills while driving")
	run(40, false)
	check(mash(3) == 1, key, "waiting longer should not store more than one")
	check(pushed == 0, key, "the boost mod itself should not push")
	for _, fired in ipairs(world.fired) do
		check(fired.message.kind == hero[2], key, "wrong power: " .. fired.message.kind)
		for field, value in pairs(heroSettings) do check(fired.message[field] == value, key, field .. " should come from the jbeam") end
	end
end

print("themePacksBoost_test: " .. count .. " checks passed")
